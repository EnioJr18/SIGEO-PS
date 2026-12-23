from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.db import close_old_connections
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from apps.events.models import EventoSocial, Inscricao
from apps.events.services.enrollments import inscrever_participante


User = get_user_model()


class InscricaoRegrasAPITests(APITestCase):
    def setUp(self):
        self.organizador = User.objects.create_user(
            username="org_inscricoes", password="pass", role="organizador"
        )
        self.participante = User.objects.create_user(
            username="participante_a", password="pass", role="comum"
        )
        self.outro_participante = User.objects.create_user(
            username="participante_b", password="pass", role="comum"
        )
        self.terceiro_participante = User.objects.create_user(
            username="participante_c", password="pass", role="comum"
        )
        self.evento = self.criar_evento()

    def criar_evento(self, **overrides):
        dados = {
            "titulo": "Projeto de teste de inscrições",
            "descricao": "Descrição para os testes.",
            "categoria": "educacao",
            "vagas": 2,
            "data_hora": timezone.now() + timedelta(days=5),
            "localizacao": Point(-35.7, -9.6, srid=4326),
            "organizador": self.organizador,
        }
        dados.update(overrides)
        return EventoSocial.objects.create(**dados)

    def inscrever(self, participante, evento=None):
        self.client.force_authenticate(user=participante)
        return self.client.post(
            reverse("inscrever-evento"),
            {"evento": (evento or self.evento).pk},
            format="json",
        )

    def cancelar(self, participante, evento=None):
        self.client.force_authenticate(user=participante)
        return self.client.delete(
            reverse("cancelar-inscricao", kwargs={"evento_id": (evento or self.evento).pk})
        )

    def test_vaga_disponivel_confirma_inscricao(self):
        response = self.inscrever(self.participante)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], "confirmada")

    def test_ultima_vaga_e_confirmada_e_inscricao_seguinte_fica_pendente(self):
        self.evento.vagas = 1
        self.evento.save(update_fields=["vagas"])

        primeira = self.inscrever(self.participante)
        segunda = self.inscrever(self.outro_participante)

        self.assertEqual(primeira.data["status"], "confirmada")
        self.assertEqual(segunda.data["status"], "pendente")
        self.assertEqual(
            Inscricao.objects.filter(evento=self.evento, status="confirmada").count(), 1
        )

    def test_evento_lotado_mantem_novas_inscricoes_na_lista_de_espera(self):
        self.evento.vagas = 1
        self.evento.save(update_fields=["vagas"])
        self.inscrever(self.participante)

        segunda = self.inscrever(self.outro_participante)
        terceira = self.inscrever(self.terceiro_participante)

        self.assertEqual(segunda.data["status"], "pendente")
        self.assertEqual(terceira.data["status"], "pendente")
        self.assertEqual(
            Inscricao.objects.filter(evento=self.evento, status="confirmada").count(), 1
        )

    def test_cancelamento_confirmado_preserva_registro_e_promove_mais_antigo(self):
        agora = timezone.now()
        confirmada = Inscricao.objects.create(
            participante=self.participante,
            evento=self.evento,
            status="confirmada",
        )
        Inscricao.objects.filter(pk=confirmada.pk).update(data_inscricao=agora - timedelta(days=3))
        confirmada.refresh_from_db()
        mais_antiga = Inscricao.objects.create(
            participante=self.outro_participante,
            evento=self.evento,
            status="pendente",
        )
        Inscricao.objects.filter(pk=mais_antiga.pk).update(data_inscricao=agora - timedelta(days=2))
        mais_antiga.refresh_from_db()
        mais_nova = Inscricao.objects.create(
            participante=self.terceiro_participante,
            evento=self.evento,
            status="pendente",
        )
        Inscricao.objects.filter(pk=mais_nova.pk).update(data_inscricao=agora - timedelta(days=1))
        mais_nova.refresh_from_db()
        data_original = confirmada.data_inscricao

        response = self.cancelar(self.participante)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        confirmada.refresh_from_db()
        mais_antiga.refresh_from_db()
        mais_nova.refresh_from_db()
        self.assertEqual(confirmada.status, "cancelada")
        self.assertEqual(confirmada.data_inscricao, data_original)
        self.assertEqual(mais_antiga.status, "confirmada")
        self.assertEqual(mais_nova.status, "pendente")
        self.assertEqual(response.data["promovida"], {"status": "confirmada"})

    def test_cancelamento_pendente_nao_promove_outro_participante(self):
        confirmada = Inscricao.objects.create(
            participante=self.participante, evento=self.evento, status="confirmada"
        )
        pendente = Inscricao.objects.create(
            participante=self.outro_participante, evento=self.evento, status="pendente"
        )
        outra_pendente = Inscricao.objects.create(
            participante=self.terceiro_participante, evento=self.evento, status="pendente"
        )

        response = self.cancelar(self.outro_participante)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        confirmada.refresh_from_db()
        pendente.refresh_from_db()
        outra_pendente.refresh_from_db()
        self.assertEqual(confirmada.status, "confirmada")
        self.assertEqual(pendente.status, "cancelada")
        self.assertEqual(outra_pendente.status, "pendente")
        self.assertIsNone(response.data["promovida"])

    def test_reativacao_reutiliza_registro_e_preserva_data_original(self):
        data_original = timezone.now() - timedelta(days=4)
        existente = Inscricao.objects.create(
            participante=self.participante,
            evento=self.evento,
            status="cancelada",
        )
        Inscricao.objects.filter(pk=existente.pk).update(data_inscricao=data_original)
        existente.refresh_from_db()

        response = self.inscrever(self.participante)

        existente.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["inscricao"]["id"], existente.pk)
        self.assertEqual(existente.status, "confirmada")
        self.assertEqual(existente.data_inscricao, data_original)

    def test_reativacao_com_evento_lotado_retorna_a_lista_de_espera(self):
        self.evento.vagas = 1
        self.evento.save(update_fields=["vagas"])
        Inscricao.objects.create(
            participante=self.outro_participante,
            evento=self.evento,
            status="confirmada",
        )
        data_original = timezone.now() - timedelta(days=3)
        existente = Inscricao.objects.create(
            participante=self.participante,
            evento=self.evento,
            status="cancelada",
        )
        Inscricao.objects.filter(pk=existente.pk).update(data_inscricao=data_original)
        existente.refresh_from_db()

        response = self.inscrever(self.participante)

        existente.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(existente.status, "pendente")
        self.assertEqual(existente.data_inscricao, data_original)

    def test_inscricao_duplicada_retorna_400_sem_criar_outro_registro(self):
        Inscricao.objects.create(
            participante=self.participante, evento=self.evento, status="confirmada"
        )

        response = self.inscrever(self.participante)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Inscricao.objects.filter(evento=self.evento).count(), 1)

    def test_nao_permite_autoinscricao_do_organizador(self):
        evento_proprio = self.criar_evento(organizador=self.participante)
        self.client.force_authenticate(user=self.participante)

        response = self.client.post(
            reverse("inscrever-evento"), {"evento": evento_proprio.pk}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_nao_permite_inscricao_em_evento_passado(self):
        evento_passado = self.criar_evento(data_hora=timezone.now() - timedelta(minutes=1))

        response = self.inscrever(self.participante, evento_passado)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_nao_permite_inscricao_em_evento_cancelado(self):
        evento_cancelado = self.criar_evento(cancelado=True)

        response = self.inscrever(self.participante, evento_cancelado)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_nao_permite_reduzir_vagas_abaixo_das_confirmadas(self):
        Inscricao.objects.create(
            participante=self.participante, evento=self.evento, status="confirmada"
        )
        Inscricao.objects.create(
            participante=self.outro_participante, evento=self.evento, status="confirmada"
        )
        self.client.force_authenticate(user=self.organizador)

        response = self.client.patch(
            reverse("evento-detail", kwargs={"pk": self.evento.pk}),
            {"vagas": 1},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.evento.refresh_from_db()
        self.assertEqual(self.evento.vagas, 2)


class InscricaoConcorrenciaTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.organizador = User.objects.create_user(
            username="org_concorrencia", password="pass", role="organizador"
        )
        self.participantes = [
            User.objects.create_user(username=f"concorrente_{i}", password="pass", role="comum")
            for i in range(2)
        ]
        self.evento = EventoSocial.objects.create(
            titulo="Evento concorrente",
            descricao="Evento de teste transacional.",
            categoria="educacao",
            vagas=1,
            data_hora=timezone.now() + timedelta(days=5),
            localizacao=Point(-35.7, -9.6, srid=4326),
            organizador=self.organizador,
        )

    def test_concorrencia_na_ultima_vaga_nao_excede_capacidade(self):
        barreira = Barrier(2)

        def tentar_inscricao(participante_id):
            close_old_connections()
            try:
                participante = User.objects.get(pk=participante_id)
                barreira.wait(timeout=10)
                return inscrever_participante(
                    evento_id=self.evento.pk,
                    participante=participante,
                ).status
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(tentar_inscricao, [p.pk for p in self.participantes]))

        self.assertCountEqual(resultados, ["confirmada", "pendente"])
        self.assertEqual(
            Inscricao.objects.filter(evento=self.evento, status="confirmada").count(), 1
        )
