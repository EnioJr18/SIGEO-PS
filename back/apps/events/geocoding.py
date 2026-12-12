import hashlib
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import caches
from redis.exceptions import RedisError
from rest_framework.exceptions import APIException, Throttled

from sigeo_core.throttling import RateLimitStorageUnavailable


GEOCODING_CACHE_SECONDS = 60 * 60 * 24
NOMINATIM_MIN_INTERVAL_SECONDS = 1


class NominatimUnavailable(APIException):
    status_code = 503
    default_detail = "Não foi possível consultar o serviço de endereços agora. Tente novamente."
    default_code = "geocoding_unavailable"


def normalize_query(query):
    return " ".join((query or "").split())


def _cache_key(query, *, limit, countrycodes):
    normalized = normalize_query(query).casefold()
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return f"nominatim:search:{countrycodes}:{limit}:{digest}"


def search_nominatim(query, *, limit, countrycodes="br"):
    normalized = normalize_query(query)
    if not normalized:
        return []

    geocoding_cache = caches["geocoding"]
    cache_key = _cache_key(normalized, limit=limit, countrycodes=countrycodes)
    try:
        cached = geocoding_cache.get(cache_key)
    except (RedisError, OSError) as exc:
        raise RateLimitStorageUnavailable() from exc
    if cached is not None:
        return cached

    rate_cache = caches["ratelimit"]
    try:
        has_global_slot = rate_cache.add(
            "nominatim:global-outbound-slot",
            "1",
            timeout=NOMINATIM_MIN_INTERVAL_SECONDS,
        )
    except (RedisError, OSError) as exc:
        raise RateLimitStorageUnavailable() from exc
    if not has_global_slot:
        raise Throttled(
            wait=NOMINATIM_MIN_INTERVAL_SECONDS,
            detail="Limite global de consultas ao serviço de endereços atingido.",
        )

    params = urlencode({
        "format": "jsonv2",
        "addressdetails": 1,
        "limit": limit,
        "countrycodes": countrycodes,
        "q": normalized,
    })
    request = Request(
        f"https://nominatim.openstreetmap.org/search?{params}",
        headers={
            "Accept-Language": "pt-BR",
            "User-Agent": settings.NOMINATIM_USER_AGENT,
        },
    )

    try:
        with urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise NominatimUnavailable() from exc

    if not isinstance(payload, list):
        raise NominatimUnavailable()

    try:
        geocoding_cache.set(cache_key, payload, timeout=GEOCODING_CACHE_SECONDS)
    except (RedisError, OSError) as exc:
        # The request was rate-limited, but fail closed if shared caching failed.
        raise RateLimitStorageUnavailable() from exc
    return payload
