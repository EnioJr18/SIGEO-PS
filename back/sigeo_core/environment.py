import re
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured


LOOPBACK = {"localhost", "127.0.0.1", "::1"}
LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
LOCAL_SECRET = "sigeo-development-only"
HOSTNAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", re.IGNORECASE | re.ASCII)


def allowed_hosts(values, mode):
    if mode != "production":
        hosts = values or LOCAL_HOSTS
        if not set(hosts).issubset(LOCAL_HOSTS):
            raise ImproperlyConfigured("ALLOWED_HOSTS deve conter somente hosts de loopback no desenvolvimento.")
        return [*hosts, "testserver"] if mode == "test" else hosts
    if not values or any(
        len(host) > 253 or not all(HOSTNAME.fullmatch(label) for label in host.split("."))
        for host in values
    ):
        raise ImproperlyConfigured("ALLOWED_HOSTS precisa listar hosts explícitos, sem esquema, porta ou wildcard.")
    return values


def signing_secret(value, mode):
    if mode != "production":
        return value or LOCAL_SECRET
    if (
        len(value) < 50
        or len(set(value)) < 8
        or value.startswith(("django-insecure-", "sigeo-"))
        or value != value.strip()
    ):
        raise ImproperlyConfigured("Configure SECRET_KEY de produção com uma chave forte e exclusiva.")
    return value


def validate_database(config, mode):
    if mode == "production":
        return
    hosts = {"db"} if mode == "docker" else LOOPBACK
    if mode == "test":
        hosts = LOOPBACK | {"db"}
    name = "sigeo_ps_test" if mode == "test" else "sigeo_ps"
    if (
        config.get("HOST") not in hosts
        or config.get("NAME") != name
        or config.get("OPTIONS", {}).get("sslmode") not in {None, "disable"}
        or set(config.get("OPTIONS", {})) - {"sslmode"}
    ):
        raise ImproperlyConfigured("O ambiente exige PostgreSQL/PostGIS local e o banco reservado para seu modo.")


def validate_redis(value, mode):
    try:
        url = urlsplit(value)
        port = url.port
    except ValueError:
        raise ImproperlyConfigured("REDIS_URL inválida.") from None
    if url.scheme not in {"redis", "rediss"} or not url.hostname or port == 0:
        raise ImproperlyConfigured("REDIS_URL precisa apontar para Redis.")
    if mode == "production":
        return
    hosts = {"redis"} if mode == "docker" else LOOPBACK
    if mode == "test":
        hosts = LOOPBACK | {"redis"}
    path = "/2" if mode == "test" else "/0"
    if url.hostname not in hosts or url.path != path or url.query or url.fragment:
        raise ImproperlyConfigured("O ambiente exige Redis local com a base reservada para seu modo.")
