from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from ipaddress import IPv6Address
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.gis.geos import Point
from django.db import connection
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.events.models import EventoSocial, Inscricao
from apps.users.services.privacy.preparation import coordinate_cancel_future_projects, register_preparation
from apps.users.models import (
    ClosureCancellationAuthorization, ClosureCommunication, ClosureCommunicationEvent,
    ClosurePreparation, ClosureProjectCancellation, PrivacyRequest,
)

User = get_user_model()


class ClosurePreparationTests(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username="prep-organizer", role="organizador")
        self.participant = User.objects.create_user(username="prep-participant", email="person@example.test", role="comum")
        self.no_email = User.objects.create_user(username="prep-no-email", role="comum")
        self.reviewer = User.objects.create_user(username="prep-reviewer", role="admin", is_staff=True)
        self.reviewer.user_permissions.add(Permission.objects.get(codename="review_privacyrequest"))
        self.closure = PrivacyRequest.objects.create(subject=self.organizer, status="em_analise", version=2)
        self.future = self.make_event("Future", 5)
        self.past = self.make_event("Past", -5)
        self.cancelled = self.make_event("Cancelled", 6, cancelled=True)
        self.confirmed = Inscricao.objects.create(evento=self.future, participante=self.participant, status="confirmada")
        self.waiting = Inscricao.objects.create(evento=self.future, participante=self.no_email, status="pendente")
        self.historical = Inscricao.objects.create(evento=self.past, participante=self.participant, status="confirmada")
        self.already_cancelled = Inscricao.objects.create(evento=self.cancelled, participante=self.no_email, status="cancelada")
        self.base = f"/api/admin/privacy-requests/{self.closure.pk}/"
        self.client.defaults["REMOTE_ADDR"] = str(IPv6Address(uuid4().int))
        self.client.force_authenticate(user=self.reviewer)

    def make_event(self, title, days, cancelled=False):
        return EventoSocial.objects.create(
            titulo=title, descricao="Demo", categoria="educacao", vagas=1,
            data_hora=timezone.now() + timedelta(days=days),
            localizacao=Point(-35.7, -9.6, srid=4326),
            organizador=self.organizer, cancelado=cancelled,
        )

    def register(self, version=2):
        return self.client.post(self.base + "preparacoes/", {"expected_version": version}, format="json")

    def test_inventory_plan_and_affected_list_are_read_only_and_minimal(self):
        before = (ClosurePreparation.objects.count(), ClosureCommunication.objects.count())
        response = self.client.get(self.base + "vinculos/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["versao_solicitacao"], 2)
        self.assertFalse(response.data["execucao_possivel"])
        categories = {project["id"]: project["categoria_operacional"] for project in response.data["projetos"]}
        self.assertEqual(categories, {
            self.future.pk: "futuro_ativo", self.past.pk: "passado_sem_confirmacao_conclusao",
            self.cancelled.pk: "futuro_cancelado",
        })
        self.assertIn("projetos_futuros_ativos", response.data["bloqueios"])
        self.assertEqual(response.data["inscricoes_afetadas_total"], 2)
        self.assertEqual(self.client.get(self.base + "plano/").status_code, 200)
        affected = self.client.get(self.base + "inscricoes-afetadas/?page_size=1")
        self.assertEqual((affected.status_code, affected.data["count"], len(affected.data["results"])), (200, 2, 1))
        self.assertNotIn("person@example.test", str(response.data) + str(affected.data))
        self.assertNotIn("prep-participant", str(response.data) + str(affected.data))
        self.assertEqual(before, (ClosurePreparation.objects.count(), ClosureCommunication.objects.count()))

    def test_reviewer_only_and_terminal_or_stale_preparation_conflicts(self):
        for user, expected in [(None, 401), (self.organizer, 403), (self.participant, 403)]:
            self.client.force_authenticate(user=user)
            self.assertEqual(self.client.get(self.base + "vinculos/").status_code, expected)
            self.assertEqual(self.register().status_code, expected)
        self.client.force_authenticate(user=self.reviewer)
        self.assertEqual(self.register(1).status_code, 409)
        self.closure.status = "cancelada"
        self.closure.save(update_fields=["status"])
        self.assertEqual(self.register().status_code, 409)
        self.assertFalse(ClosurePreparation.objects.exists())
        self.assertFalse(EventoSocial.objects.get(pk=self.future.pk).cancelado)

    def test_registration_is_idempotent_and_tracks_communication_without_delivery_claim(self):
        first = self.register()
        repeated = self.register()
        self.assertEqual((first.status_code, repeated.status_code), (201, 200))
        self.assertEqual(first.data["id"], repeated.data["id"])
        self.assertEqual(ClosurePreparation.objects.count(), 1)
        contacts = self.client.get(self.base + "comunicacoes/")
        self.assertEqual((contacts.status_code, contacts.data["count"]), (200, 2))
        self.assertCountEqual([item["status"] for item in contacts.data["results"]], ["pendente", "impossivel"])
        self.assertEqual(ClosureCommunicationEvent.objects.count(), 2)
        self.assertEqual(self.client.get(self.base + "pendencias/").data["execucao_possivel"], False)
        self.assertFalse(EventoSocial.objects.get(pk=self.future.pk).cancelado)
        self.assertEqual(Inscricao.objects.get(pk=self.confirmed.pk).status, "confirmada")

    def test_communication_update_is_structured_audited_and_not_delivery(self):
        self.register()
        communication = ClosureCommunication.objects.get(enrollment=self.confirmed)
        url = self.base + f"comunicacoes/{communication.pk}/"
        payload = {"expected_version": 1, "status": "registrada", "reason_code": "tentativa_manual_registrada"}
        first = self.client.patch(url, payload, format="json")
        self.assertEqual((first.status_code, first.data["version"]), (200, 2))
        self.assertEqual(self.client.patch(url, payload, format="json").status_code, 200)
        self.assertEqual(ClosureCommunicationEvent.objects.filter(communication=communication).count(), 2)
        self.assertEqual(self.client.patch(url, {**payload, "status": "falha"}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(url, {**payload, "status": "falha", "reason_code": "tentativa_falhou"}, format="json").status_code, 409)
        self.assertFalse(self.client.get(self.base + "pendencias/").data["execucao_possivel"])

    def test_internal_execution_requires_distinct_permission_and_durable_gate(self):
        preparation = ClosurePreparation.objects.get(pk=self.register().data["id"])
        self.assertFalse(self.reviewer.has_perm("users.execute_privacyrequest"))
        with self.assertRaises(Exception):
            coordinate_cancel_future_projects(
                actor=self.reviewer, authorization_id=999, request_id=self.closure.pk, expected_version=2,
            )
        self.reviewer.user_permissions.add(Permission.objects.get(codename="execute_privacyrequest"))
        self.reviewer = User.objects.get(pk=self.reviewer.pk)
        approval = ClosureCancellationAuthorization.objects.create(
            request=self.closure, preparation=preparation,
            approved_by=self.reviewer, request_version=3, communication_verified=False,
        )
        self.closure.status = "autorizada"
        self.closure.version = 3
        self.closure.save(update_fields=["status", "version"])
        with self.assertRaises(Exception):
            coordinate_cancel_future_projects(
                actor=self.reviewer, authorization_id=approval.pk, request_id=self.closure.pk, expected_version=3,
            )
        self.assertFalse(EventoSocial.objects.get(pk=self.future.pk).cancelado)
        approval.communication_verified = True
        approval.save(update_fields=["communication_verified"])
        records, created = coordinate_cancel_future_projects(
            actor=self.reviewer, authorization_id=approval.pk, request_id=self.closure.pk, expected_version=3,
        )
        self.assertTrue(created)
        self.assertEqual(len(records), 1)
        self.assertEqual((records[0].confirmed_count, records[0].pending_count), (1, 1))
        self.assertTrue(EventoSocial.objects.get(pk=self.future.pk).cancelado)
        self.assertEqual(Inscricao.objects.get(pk=self.confirmed.pk).motivo_cancelamento, "projeto_cancelado")
        self.assertEqual(Inscricao.objects.get(pk=self.waiting.pk).status, "cancelada")
        self.assertEqual(Inscricao.objects.get(pk=self.historical.pk).status, "confirmada")
        self.assertEqual(Inscricao.objects.get(pk=self.already_cancelled.pk).motivo_cancelamento, "")
        self.assertEqual(ClosureProjectCancellation.objects.count(), 1)
        again, created = coordinate_cancel_future_projects(
            actor=self.reviewer, authorization_id=approval.pk, request_id=self.closure.pk, expected_version=3,
        )
        self.assertFalse(created)
        self.assertEqual(again[0].pk, records[0].pk)

    def test_internal_execution_rolls_back_project_and_enrollments(self):
        second = self.make_event("Second future", 7)
        extra = User.objects.create_user(username="prep-second-participant", role="comum")
        second_enrollment = Inscricao.objects.create(evento=second, participante=extra, status="pendente")
        preparation = ClosurePreparation.objects.get(pk=self.register().data["id"])
        self.reviewer.user_permissions.add(Permission.objects.get(codename="execute_privacyrequest"))
        self.reviewer = User.objects.get(pk=self.reviewer.pk)
        approval = ClosureCancellationAuthorization.objects.create(
            request=self.closure, preparation=preparation,
            approved_by=self.reviewer, request_version=3, communication_verified=True,
        )
        self.closure.status = "autorizada"
        self.closure.version = 3
        self.closure.save(update_fields=["status", "version"])
        original_create = ClosureProjectCancellation.objects.create
        attempts = 0

        def fail_on_second(*args, **kwargs):
            nonlocal attempts
            attempts += 1
            if attempts == 2:
                raise RuntimeError("second project audit failed")
            return original_create(*args, **kwargs)

        with patch.object(ClosureProjectCancellation.objects, "create", side_effect=fail_on_second):
            with self.assertRaises(RuntimeError):
                coordinate_cancel_future_projects(
                    actor=self.reviewer, authorization_id=approval.pk, request_id=self.closure.pk, expected_version=3,
                )
        self.assertFalse(EventoSocial.objects.get(pk=self.future.pk).cancelado)
        self.assertFalse(EventoSocial.objects.get(pk=second.pk).cancelado)
        self.assertEqual(Inscricao.objects.get(pk=self.confirmed.pk).status, "confirmada")
        self.assertEqual(Inscricao.objects.get(pk=self.waiting.pk).status, "pendente")
        self.assertEqual(Inscricao.objects.get(pk=second_enrollment.pk).status, "pendente")
        self.assertFalse(ClosureProjectCancellation.objects.exists())

    def test_new_enrollment_or_changed_project_invalidates_preparation(self):
        preparation = ClosurePreparation.objects.get(pk=self.register().data["id"])
        self.reviewer.user_permissions.add(Permission.objects.get(codename="execute_privacyrequest"))
        self.reviewer = User.objects.get(pk=self.reviewer.pk)
        approval = ClosureCancellationAuthorization.objects.create(
            request=self.closure, preparation=preparation,
            approved_by=self.reviewer, request_version=3, communication_verified=True,
        )
        newcomer = User.objects.create_user(username="newcomer", email="new@example.test", role="comum")
        new_enrollment = Inscricao.objects.create(evento=self.future, participante=newcomer, status="pendente")
        self.assertTrue(self.client.get(self.base + "pendencias/").data["preparacao_desatualizada"])
        self.closure.status = "autorizada"
        self.closure.version = 3
        self.closure.save(update_fields=["status", "version"])
        with self.assertRaises(Exception):
            coordinate_cancel_future_projects(
                actor=self.reviewer, authorization_id=approval.pk, request_id=self.closure.pk, expected_version=3,
            )
        self.assertFalse(EventoSocial.objects.get(pk=self.future.pk).cancelado)
        self.assertEqual(Inscricao.objects.get(pk=new_enrollment.pk).status, "pendente")
        new_enrollment.delete()
        self.future.data_hora += timedelta(days=1)
        self.future.save(update_fields=["data_hora"])
        with self.assertRaises(Exception):
            coordinate_cancel_future_projects(
                actor=self.reviewer, authorization_id=approval.pk, request_id=self.closure.pk, expected_version=3,
            )
        self.assertFalse(ClosureProjectCancellation.objects.exists())

    def test_unexpected_legacy_enrollment_status_is_reported_as_blocker(self):
        self.confirmed.status = "legado_invalido"
        self.confirmed.save(update_fields=["status"])
        plan = self.client.get(self.base + "plano/")
        self.assertEqual(plan.status_code, 200)
        self.assertIn("status_inscricao_desconhecido", plan.data["bloqueios"])
        self.assertFalse(plan.data["execucao_possivel"])

    def test_communication_on_stale_request_is_rejected(self):
        self.register()
        communication = ClosureCommunication.objects.get(enrollment=self.confirmed)
        self.closure.version = 3
        self.closure.save(update_fields=["version"])
        response = self.client.patch(self.base + f"comunicacoes/{communication.pk}/", {
            "expected_version": 1, "status": "falha", "reason_code": "tentativa_falhou",
        }, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(ClosureCommunication.objects.get(pk=communication.pk).status, "pendente")
        self.assertEqual(ClosureCommunicationEvent.objects.filter(communication=communication).count(), 1)


class ClosureCancellationConcurrencyTests(TransactionTestCase):
    def test_two_calls_cancel_each_project_only_once(self):
        self.assertEqual(connection.settings_dict["NAME"], "sigeo_ps_test")
        organizer = User.objects.create_user(username="race-organizer", role="organizador")
        reviewer = User.objects.create_user(username="race-reviewer", role="admin", is_staff=True)
        reviewer.user_permissions.add(
            Permission.objects.get(codename="review_privacyrequest"),
            Permission.objects.get(codename="execute_privacyrequest"),
        )
        closure = PrivacyRequest.objects.create(subject=organizer, status="em_analise", version=2)
        project = EventoSocial.objects.create(
            titulo="Race", descricao="Demo", categoria="educacao", vagas=1,
            data_hora=timezone.now() + timedelta(days=5),
            localizacao=Point(-35.7, -9.6, srid=4326), organizador=organizer,
        )
        participant = User.objects.create_user(username="race-participant", role="comum")
        enrollment = Inscricao.objects.create(evento=project, participante=participant, status="confirmada")
        preparation, _ = register_preparation(actor=reviewer, request_id=closure.pk, expected_version=2)
        approval = ClosureCancellationAuthorization.objects.create(
            request=closure, preparation=preparation, approved_by=reviewer,
            request_version=3, communication_verified=True,
        )
        closure.status = "autorizada"
        closure.version = 3
        closure.save(update_fields=["status", "version"])
        barrier = Barrier(2)

        def run():
            reviewer_copy = User.objects.get(pk=reviewer.pk)
            barrier.wait(timeout=10)
            records, created = coordinate_cancel_future_projects(
                actor=reviewer_copy, authorization_id=approval.pk, request_id=closure.pk, expected_version=3,
            )
            return records[0].pk, created

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: run(), range(2)))
        self.assertEqual(results[0][0], results[1][0])
        self.assertCountEqual([result[1] for result in results], [True, False])
        self.assertEqual(ClosureProjectCancellation.objects.filter(project=project).count(), 1)
        self.assertTrue(EventoSocial.objects.get(pk=project.pk).cancelado)
        self.assertEqual(Inscricao.objects.get(pk=enrollment.pk).motivo_cancelamento, "projeto_cancelado")
