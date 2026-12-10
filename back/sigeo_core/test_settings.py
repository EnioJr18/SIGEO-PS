import os

from .settings import *  # noqa: F403


if MODE != "test":  # noqa: F405
    raise ImproperlyConfigured("Use DJANGO_SETTINGS_MODULE=sigeo_core.test_settings para os testes.")  # noqa: F405

for cache_alias, cache_config in CACHES.items():  # noqa: F405
    cache_config["KEY_PREFIX"] = f"sigeo:test:{cache_alias}"


database = DATABASES["default"]  # noqa: F405
if database["HOST"] == "db" and os.environ.get("SIGEO_ALLOW_DOCKER_TEST_DB") != "true":
    raise ImproperlyConfigured("O host Docker 'db' exige SIGEO_ALLOW_DOCKER_TEST_DB=true.")  # noqa: F405
if os.environ.get("SIGEO_TEST_DATABASE_NAME", "sigeo_ps_test") != "sigeo_ps_test":
    raise ImproperlyConfigured("O banco de testes precisa se chamar sigeo_ps_test.")  # noqa: F405
database["TEST"] = {"NAME": "sigeo_ps_test"}

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
