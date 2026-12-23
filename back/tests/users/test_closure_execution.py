from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from ipaddress import IPv6Address
from threading import Barrier, Event
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.gis.geos import Point
from django.db import connection
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.events.models import EventoSocial, Inscricao
from apps.events.services.enrollments import inscrever_participante
from apps.users.services.privacy.execution import authorize_closure, execute_closure
from apps.users.services.privacy.preparation import register_preparation
from apps.users.models import (
    ClosureCancellationAuthorization, ClosureCommunication, ClosureProjectCancellation,
    PrivacyRequest, PrivacyRequestEvent,
)

User = get_user_model()


def event_for(owner, title="Futuro"):
    return EventoSocial.objects.create(
        titulo=title, descricao="Teste", categoria="educacao", vagas=3,
        data_hora=timezone.now() + timedelta(days=10),
        localizacao=Point(-35.7, -9.6, srid=4326), organizador=owner,
    )


class ClosureExecutionAPITests(APITestCase):
    def setUp(self):
        self.subject = User.objects.create_user("close-subject", password="StrongPass123!", role="organizador")
        self.reviewer = User.objects.create_user("close-reviewer", role="admin", is_staff=True)
        self.authorizer = User.objects.create_user("close-authorizer", role="admin", is_staff=True)
        self.executor = User.objects.create_user("close-executor", role="admin", is_staff=True)
        self.root = User.objects.create_superuser("close-root", password="StrongPass123!")
        self.reviewer.user_permissions.add(Permission.objects.get(codename="review_privacyrequest"))
        for user in (self.authorizer, self.executor):
            user.user_permissions.add(Permission.objects.get(codename="execute_privacyrequest"))
        self.closure = PrivacyRequest.objects.create(subject=self.subject, status="em_analise", version=2)
        self.project = event_for(self.subject)
        self.base = f"/api/admin/privacy-requests/{self.closure.pk}/"
        self.client.defaults["REMOTE_ADDR"] = str(IPv6Address(uuid4().int))

    def prepare(self):
        register_preparation(actor=self.reviewer, request_id=self.closure.pk, expected_version=2)

    def post(self, path, user, version, confirmation):
        self.client.force_authenticate(user=user)
        return self.client.post(self.base + path, {
            "expected_version": version, "confirmation": confirmation,
        }, format="json")

    def test_separate_authorization_execution_and_reactivation_preserve_records(self):
        self.prepare()
        self.client.force_authenticate(user=self.reviewer)
        eligibility = self.client.get(self.base + "elegibilidade/")
        self.assertEqual(eligibility.status_code, 200)
        self.assertFalse(eligibility.data["pode_autorizar"])
        self.assertEqual(self.post("autorizar/", self.reviewer, 2, "AUTORIZAR ENCERRAMENTO").status_code, 403)
        authorized = self.post("autorizar/", self.authorizer, 2, "AUTORIZAR ENCERRAMENTO")
        self.assertEqual((authorized.status_code, authorized.data["status"], authorized.data["versao_solicitacao"]),
                         (201, "autorizada", 3))
        self.assertEqual(self.post("autorizar/", self.authorizer, 2, "AUTORIZAR ENCERRAMENTO").status_code, 200)
        self.client.force_authenticate(user=self.subject)
        self.assertEqual(self.client.post(f"/api/users/encerramento/{self.closure.pk}/cancelar/").status_code, 409)
        self.assertFalse(self.client.get("/api/users/encerramento/").data[0]["can_cancel"])
        self.assertEqual(self.post("executar/", self.authorizer, 3, "DESATIVAR CONTA").status_code, 409)
        executed = self.post("executar/", self.executor, 3, "DESATIVAR CONTA")
        self.assertEqual((executed.status_code, executed.data["status"]), (200, "concluida"))
        self.assertEqual(self.post("executar/", self.executor, 3, "DESATIVAR CONTA").status_code, 200)
        self.subject.refresh_from_db()
        self.assertFalse(self.subject.is_active)
        self.assertTrue(EventoSocial.objects.get(pk=self.project.pk).cancelado)
        self.assertEqual(ClosureProjectCancellation.objects.filter(request=self.closure).count(), 1)
        self.assertEqual(PrivacyRequestEvent.objects.filter(request=self.closure, reason_code="execution_completed").count(), 1)
        self.assertEqual(self.post("reativar/", self.executor, 4, "REATIVAR CONTA").status_code, 403)
        reactivated = self.post("reativar/", self.root, 4, "REATIVAR CONTA")
        self.assertEqual((reactivated.status_code, reactivated.data["status"]), (200, "reativada"))
        self.subject.refresh_from_db()
        self.assertTrue(self.subject.is_active)
        self.assertTrue(EventoSocial.objects.get(pk=self.project.pk).cancelado)
        self.assertEqual(PrivacyRequestEvent.objects.filter(request=self.closure).count(), 3)

    def test_execution_requires_authentication_permission_and_exact_confirmation(self):
        self.prepare()
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.post(self.base + "autorizar/", {
            "expected_version": 2, "confirmation": "AUTORIZAR ENCERRAMENTO",
        }, format="json").status_code, 401)
        self.assertEqual(self.post("autorizar/", self.reviewer, 2, "AUTORIZAR ENCERRAMENTO").status_code, 403)
        self.assertEqual(self.post("autorizar/", self.authorizer, 2, "autorizar encerramento").status_code, 400)
        self.assertFalse(ClosureCancellationAuthorization.objects.exists())
        self.assertEqual(self.post("executar/", self.executor, 2, "DESATIVAR CONTA").status_code, 409)
        self.assertTrue(self.subject.is_active)

    def test_profile_exposes_admin_navigation_capability_only_to_permitted_staff(self):
        for user, allowed in ((self.subject, False), (self.reviewer, True),
                              (self.authorizer, True), (self.root, True)):
            self.client.force_authenticate(user=user)
            self.assertEqual(self.client.get("/api/users/perfil/").data["can_manage_closure"], allowed)

    def test_communication_without_verified_channel_blocks_authorization(self):
        participant = User.objects.create_user("affected", email="affected@example.test", role="comum")
        enrollment = Inscricao.objects.create(evento=self.project, participante=participant, status="confirmada")
        self.prepare()
        communication = ClosureCommunication.objects.get(enrollment=enrollment)
        communication.status = "registrada"
        communication.reason_code = "tentativa_manual_registrada"
        communication.save(update_fields=["status", "reason_code"])
        self.client.force_authenticate(user=self.authorizer)
        eligibility = self.client.get(self.base + "elegibilidade/")
        self.assertIn("comunicacao_sem_procedimento_verificavel", eligibility.data["bloqueios"])
        self.assertFalse(eligibility.data["pode_autorizar"])
        self.assertEqual(self.post("autorizar/", self.authorizer, 2, "AUTORIZAR ENCERRAMENTO").status_code, 409)
        communication.status = "falha"
        communication.reason_code = "tentativa_falhou"
        communication.save(update_fields=["status", "reason_code"])
        self.assertEqual(self.post("autorizar/", self.authorizer, 2, "AUTORIZAR ENCERRAMENTO").status_code, 409)
        self.assertFalse(ClosureCancellationAuthorization.objects.exists())
        self.assertFalse(EventoSocial.objects.get(pk=self.project.pk).cancelado)

    def test_invalid_contact_cannot_be_declared_delivered(self):
        participant = User.objects.create_user("no-contact", role="comum")
        Inscricao.objects.create(evento=self.project, participante=participant, status="pendente")
        self.prepare()
        self.assertEqual(ClosureCommunication.objects.get().status, "impossivel")
        response = self.post("autorizar/", self.authorizer, 2, "AUTORIZAR ENCERRAMENTO")
        self.assertEqual(response.status_code, 409)

    def test_active_future_enrollment_of_subject_blocks_authorization(self):
        other_owner = User.objects.create_user("other-organizer", role="organizador")
        other_project = event_for(other_owner, "Outro")
        Inscricao.objects.create(evento=other_project, participante=self.subject, status="confirmada")
        self.prepare()
        response = self.post("autorizar/", self.authorizer, 2, "AUTORIZAR ENCERRAMENTO")
        self.assertEqual(response.status_code, 409)
        self.assertTrue(self.subject.is_active)

    def test_cancelled_project_with_legacy_active_enrollment_blocks_authorization(self):
        self.project.cancelado = True
        self.project.save(update_fields=["cancelado"])
        participant = User.objects.create_user("legacy-affected", role="comum")
        Inscricao.objects.create(evento=self.project, participante=participant, status="confirmada")
        self.prepare()
        self.client.force_authenticate(user=self.authorizer)
        eligibility = self.client.get(self.base + "elegibilidade/")
        self.assertIn("projeto_cancelado_com_inscricoes_ativas", eligibility.data["bloqueios"])
        self.assertEqual(self.post("autorizar/", self.authorizer, 2, "AUTORIZAR ENCERRAMENTO").status_code, 409)

    def test_stale_plan_requires_reopening_and_new_authorization(self):
        self.prepare()
        self.post("autorizar/", self.authorizer, 2, "AUTORIZAR ENCERRAMENTO")
        self.project.data_hora += timedelta(days=1)
        self.project.save(update_fields=["data_hora"])
        self.assertEqual(self.post("executar/", self.executor, 3, "DESATIVAR CONTA").status_code, 409)
        self.assertEqual(self.post("reabrir-analise/", self.executor, 3, "REABRIR ANALISE").status_code, 200)
        self.client.force_authenticate(user=self.subject)
        self.assertFalse(self.client.get("/api/users/encerramento/").data[0]["can_cancel"])
        self.assertEqual(self.client.post(f"/api/users/encerramento/{self.closure.pk}/cancelar/").status_code, 409)
        self.client.force_authenticate(user=self.reviewer)
        self.assertEqual(self.client.post(self.base + "preparacoes/", {"expected_version": 4}, format="json").status_code, 201)
        self.assertEqual(self.post("autorizar/", self.authorizer, 4, "AUTORIZAR ENCERRAMENTO").status_code, 201)
        self.assertEqual(self.post("executar/", self.executor, 5, "DESATIVAR CONTA").status_code, 200)

    def test_jwt_access_refresh_and_login_are_revoked_even_after_reactivation(self):
        login = self.client.post("/api/users/login/", {"username": self.subject.username,
                                                         "password": "StrongPass123!"}, format="json")
        self.assertEqual(login.status_code, 200)
        old_access, old_refresh = login.data["access"], login.data["refresh"]
        self.prepare()
        self.post("autorizar/", self.authorizer, 2, "AUTORIZAR ENCERRAMENTO")
        self.post("executar/", self.executor, 3, "DESATIVAR CONTA")
        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        self.assertEqual(self.client.get("/api/users/perfil/").status_code, 401)
        self.client.credentials()
        self.assertEqual(self.client.post("/api/users/token/refresh/", {"refresh": old_refresh}, format="json").status_code, 401)
        self.assertEqual(self.client.post("/api/users/login/", {"username": self.subject.username,
                                                                 "password": "StrongPass123!"}, format="json").status_code, 401)
        self.post("reativar/", self.root, 4, "REATIVAR CONTA")
        self.client.force_authenticate(user=None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        self.assertEqual(self.client.get("/api/users/perfil/").status_code, 401)
        self.client.credentials()
        self.assertEqual(self.client.post("/api/users/token/refresh/", {"refresh": old_refresh}, format="json").status_code, 401)
        self.assertEqual(self.client.post("/api/users/login/", {"username": self.subject.username,
                                                                 "password": "StrongPass123!"}, format="json").status_code, 200)

    def test_failure_after_project_cancellation_rolls_back_everything(self):
        second = event_for(self.subject, "Segundo")
        self.prepare()
        self.post("autorizar/", self.authorizer, 2, "AUTORIZAR ENCERRAMENTO")
        original = PrivacyRequestEvent.objects.create

        def fail_completion(*args, **kwargs):
            if kwargs.get("reason_code") == PrivacyRequestEvent.Reason.EXECUTION_COMPLETED:
                raise RuntimeError("audit unavailable")
            return original(*args, **kwargs)

        with patch.object(PrivacyRequestEvent.objects, "create", side_effect=fail_completion):
            with self.assertRaises(RuntimeError):
                self.post("executar/", self.executor, 3, "DESATIVAR CONTA")
        self.subject.refresh_from_db()
        self.closure.refresh_from_db()
        self.assertTrue(self.subject.is_active)
        self.assertEqual(self.closure.status, "autorizada")
        self.assertFalse(EventoSocial.objects.get(pk=self.project.pk).cancelado)
        self.assertFalse(EventoSocial.objects.get(pk=second.pk).cancelado)
        self.assertFalse(ClosureProjectCancellation.objects.exists())
        self.assertEqual(self.post("executar/", self.executor, 3, "DESATIVAR CONTA").status_code, 200)


class ClosureExecutionConcurrencyTests(TransactionTestCase):
    def test_simultaneous_authorizations_and_executions_are_idempotent(self):
        self.assertEqual(connection.settings_dict["NAME"], "sigeo_ps_test")
        subject = User.objects.create_user("race-close-subject", role="organizador")
        reviewer = User.objects.create_user("race-close-reviewer", role="admin", is_staff=True)
        approver = User.objects.create_user("race-close-approver", role="admin", is_staff=True)
        executor = User.objects.create_user("race-close-executor", role="admin", is_staff=True)
        reviewer.user_permissions.add(Permission.objects.get(codename="review_privacyrequest"))
        for user in (approver, executor):
            user.user_permissions.add(Permission.objects.get(codename="execute_privacyrequest"))
        closure = PrivacyRequest.objects.create(subject=subject, status="em_analise", version=2)
        event_for(subject)
        register_preparation(actor=reviewer, request_id=closure.pk, expected_version=2)

        def race(operation, actor_id, version):
            barrier = Barrier(2)

            def run():
                actor = User.objects.get(pk=actor_id)
                barrier.wait(timeout=10)
                result = operation(actor=actor, request_id=closure.pk, expected_version=version)
                return result[-1]

            with ThreadPoolExecutor(max_workers=2) as pool:
                return list(pool.map(lambda _: run(), range(2)))

        self.assertCountEqual(race(authorize_closure, approver.pk, 2), [True, False])
        self.assertCountEqual(race(execute_closure, executor.pk, 3), [True, False])
        self.assertEqual(ClosureCancellationAuthorization.objects.filter(request=closure).count(), 1)
        self.assertEqual(ClosureProjectCancellation.objects.filter(request=closure).count(), 1)
        subject.refresh_from_db()
        self.assertFalse(subject.is_active)

    def test_new_signup_waits_for_cancellation_and_is_rejected(self):
        self.assertEqual(connection.settings_dict["NAME"], "sigeo_ps_test")
        subject = User.objects.create_user("race-project-owner", role="organizador")
        participant = User.objects.create_user("race-project-participant", role="comum")
        reviewer = User.objects.create_user("race-project-reviewer", role="admin", is_staff=True)
        approver = User.objects.create_user("race-project-approver", role="admin", is_staff=True)
        executor = User.objects.create_user("race-project-executor", role="admin", is_staff=True)
        reviewer.user_permissions.add(Permission.objects.get(codename="review_privacyrequest"))
        for user in (approver, executor):
            user.user_permissions.add(Permission.objects.get(codename="execute_privacyrequest"))
        closure = PrivacyRequest.objects.create(subject=subject, status="em_analise", version=2)
        project = event_for(subject)
        register_preparation(actor=reviewer, request_id=closure.pk, expected_version=2)
        authorize_closure(actor=approver, request_id=closure.pk, expected_version=2)
        at_audit = Event()
        signup_started = Event()
        release = Event()
        original_create = ClosureProjectCancellation.objects.create

        def pause_audit(*args, **kwargs):
            at_audit.set()
            if not release.wait(timeout=10):
                raise AssertionError("Cancellation was not released")
            return original_create(*args, **kwargs)

        def execute():
            return execute_closure(actor=User.objects.get(pk=executor.pk), request_id=closure.pk, expected_version=3)

        def signup():
            signup_started.set()
            try:
                inscrever_participante(evento_id=project.pk, participante=User.objects.get(pk=participant.pk))
                return "accepted"
            except Exception as exc:
                return getattr(exc, "status_code", None)

        with patch.object(ClosureProjectCancellation.objects, "create", side_effect=pause_audit):
            with ThreadPoolExecutor(max_workers=2) as pool:
                execution = pool.submit(execute)
                self.assertTrue(at_audit.wait(timeout=10))
                attempted_signup = pool.submit(signup)
                self.assertTrue(signup_started.wait(timeout=10))
                release.set()
                self.assertTrue(execution.result(timeout=10)[1])
                self.assertEqual(attempted_signup.result(timeout=10), 400)
        self.assertTrue(EventoSocial.objects.get(pk=project.pk).cancelado)
        self.assertFalse(Inscricao.objects.filter(evento=project, participante=participant).exists())
