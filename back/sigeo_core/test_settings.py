import os
from urllib.parse import urlparse

from .settings import *  # noqa: F403


test_redis_host = urlparse(REDIS_URL).hostname or ""  # noqa: F405
if test_redis_host not in {"", "localhost", "127.0.0.1", "::1", "redis"}:
    raise RuntimeError(
        "Os testes precisam usar Redis local; REDIS_URL não pode apontar para um host remoto."
    )

for cache_alias, cache_config in CACHES.items():  # noqa: F405
    cache_config["KEY_PREFIX"] = f"sigeo:test:{cache_alias}"


def _is_local_database_url(database_url):
    parsed = urlparse(database_url)
    hostname = parsed.hostname or ""
    return hostname in {"", "localhost", "127.0.0.1", "::1"}


def _database_name(database_url):
    return urlparse(database_url).path.lstrip("/")


TEST_DATABASE_URL = os.environ.get(
    "SIGEO_TEST_DATABASE_URL",
    "postgis://postgres:postgres@127.0.0.1:5432/sigeo_ps_test",
)

test_settings_module = os.environ.get("DJANGO_SETTINGS_MODULE") == "sigeo_core.test_settings"
docker_test_db_allowed = os.environ.get("SIGEO_ALLOW_DOCKER_TEST_DB") == "true"
test_database_host = urlparse(TEST_DATABASE_URL).hostname or ""

if test_database_host == "db":
    if not docker_test_db_allowed or not test_settings_module:
        raise RuntimeError(
            "O host Docker 'db' exige SIGEO_ALLOW_DOCKER_TEST_DB=true e "
            "DJANGO_SETTINGS_MODULE=sigeo_core.test_settings."
        )
elif not _is_local_database_url(TEST_DATABASE_URL):
    raise RuntimeError(
        "SIGEO_TEST_DATABASE_URL precisa apontar para um banco local. "
        "Os testes nao devem criar banco em Neon/remoto."
    )

TEST_DATABASE_NAME = os.environ.get("SIGEO_TEST_DATABASE_NAME", "test_sigeo_ps")
if TEST_DATABASE_NAME == _database_name(TEST_DATABASE_URL):
    raise RuntimeError(
        "O banco de testes precisa ter nome diferente do banco de desenvolvimento."
    )

DATABASES = {
    "default": env.db_url_config(TEST_DATABASE_URL)  # noqa: F405
}
DATABASES["default"]["ENGINE"] = "django.contrib.gis.db.backends.postgis"
DATABASES["default"]["TEST"] = {
    "NAME": TEST_DATABASE_NAME,
}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
