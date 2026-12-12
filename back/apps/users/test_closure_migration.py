from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from apps.users.models import PrivacyRequest, PrivacyRequestEvent


class ClosureMigrationCompatibilityTests(TransactionTestCase):
    def test_0007_rolls_back_and_reapplies_in_test_database(self):
        self.assertEqual(connection.settings_dict['NAME'], 'sigeo_ps_test')
        before = ('users', '0006_alter_privacyrequest_options_closurecommunication_and_more')
        executor = MigrationExecutor(connection)
        executor.migrate([before])
        try:
            with connection.cursor() as cursor:
                columns = connection.introspection.get_table_description(cursor, 'users_customuser')
            self.assertNotIn('session_version', [column.name for column in columns])
        finally:
            MigrationExecutor(connection).migrate(executor.loader.graph.leaf_nodes())

        with connection.cursor() as cursor:
            columns = connection.introspection.get_table_description(cursor, 'users_customuser')
        self.assertIn('session_version', [column.name for column in columns])

    def test_0005_preserves_0004_rows_and_expands_open_uniqueness(self):
        self.assertEqual(connection.settings_dict["NAME"], "sigeo_ps_test")
        before = ("users", "0004_privacyrequest_privacyrequestevent_and_more")
        executor = MigrationExecutor(connection)
        executor.migrate([before])
        try:
            historical_apps = executor.loader.project_state([before]).apps
            HistoricalUser = historical_apps.get_model("users", "CustomUser")
            HistoricalRequest = historical_apps.get_model("users", "PrivacyRequest")
            HistoricalEvent = historical_apps.get_model("users", "PrivacyRequestEvent")
            subject = HistoricalUser.objects.create(username="migration-subject")
            requested = HistoricalRequest.objects.create(subject_id=subject.pk, status="solicitada")
            cancelled = HistoricalRequest.objects.create(subject_id=subject.pk, status="cancelada")
            event = HistoricalEvent.objects.create(
                request_id=requested.pk, actor_id=subject.pk,
                previous_status="", next_status="solicitada", reason_code="subject_request",
            )
        finally:
            # Restore the complete test schema. Later transaction tests use
            # the additive 0006 operational tables as well as 0005.
            MigrationExecutor(connection).migrate(executor.loader.graph.leaf_nodes())

        self.assertEqual(
            list(PrivacyRequest.objects.filter(subject_id=subject.pk).order_by("id").values_list("id", "status")),
            sorted([(requested.pk, "solicitada"), (cancelled.pk, "cancelada")]),
        )
        preserved_event = PrivacyRequestEvent.objects.get(pk=event.pk)
        self.assertEqual((preserved_event.request_id, preserved_event.reason_code, preserved_event.version),
                         (requested.pk, "subject_request", None))

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT pg_get_expr(i.indpred, i.indrelid)
                FROM pg_index i
                JOIN pg_class c ON c.oid = i.indexrelid
                WHERE c.relname = %s
            """, ["unique_open_privacy_request_per_user"])
            predicate = cursor.fetchone()[0]
        for status in ("solicitada", "em_analise", "suspensa"):
            self.assertIn(status, predicate)

        for status in ("solicitada", "em_analise", "suspensa"):
            with self.subTest(status=status), self.assertRaises(IntegrityError), transaction.atomic():
                PrivacyRequest.objects.create(subject_id=subject.pk, status=status)
        denied = PrivacyRequest.objects.create(subject_id=subject.pk, status="indeferida")
        self.assertTrue(PrivacyRequest.objects.filter(pk=denied.pk).exists())
