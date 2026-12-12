import hashlib
import ipaddress
import time

from django.conf import settings
from django.core.cache import caches
from django.core.exceptions import ImproperlyConfigured
from redis.exceptions import RedisError
from rest_framework.exceptions import APIException
from rest_framework.throttling import BaseThrottle


WINDOW_SECONDS = {
    "minute": 60,
    "hour": 60 * 60,
    "day": 24 * 60 * 60,
}


class RateLimitStorageUnavailable(APIException):
    status_code = 503
    default_detail = "Proteção temporariamente indisponível. Tente novamente em instantes."
    default_code = "rate_limit_storage_unavailable"


def _current_epoch():
    return int(time.time())


def get_client_ip(request):
    remote_addr = request.META.get("REMOTE_ADDR") or "unknown"
    trusted_hops = settings.RATE_LIMIT_TRUSTED_PROXY_HOPS
    if trusted_hops <= 0:
        return remote_addr

    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")
    forwarded_addresses = [part.strip() for part in forwarded_for.split(",") if part.strip()]
    try:
        for address in forwarded_addresses:
            ipaddress.ip_address(address)
    except ValueError:
        return remote_addr

    client_index = len(forwarded_addresses) - trusted_hops
    if client_index < 0:
        return remote_addr
    return forwarded_addresses[client_index]


def _hashed_identity(identity):
    return hashlib.sha256(str(identity).encode("utf-8")).hexdigest()


def _increment_counter(key, window_seconds):
    cache = caches["ratelimit"]
    try:
        for _ in range(3):
            if cache.add(key, 1, timeout=window_seconds):
                return 1
            try:
                return cache.incr(key)
            except ValueError:
                # The fixed window expired between add() and incr().
                continue
        raise RuntimeError("Rate limit counter could not be initialized.")
    except (RedisError, OSError, RuntimeError) as exc:
        raise RateLimitStorageUnavailable() from exc


def _check_windows(scope, dimension, identity, rates):
    if not rates:
        return True, None

    now = _current_epoch()
    waits = []
    for window, limit in rates.items():
        seconds = WINDOW_SECONDS.get(window)
        if seconds is None or int(limit) < 1:
            raise ImproperlyConfigured(f"Invalid rate limit configuration: {scope}/{window}")

        bucket = now // seconds
        key = ":".join(
            (
                "sigeo",
                "throttle",
                scope,
                dimension,
                _hashed_identity(identity),
                window,
                str(bucket),
            )
        )
        count = _increment_counter(key, seconds)
        if count > int(limit):
            waits.append(seconds - (now % seconds))

    if waits:
        return False, max(waits)
    return True, None


class GlobalRateThrottle(BaseThrottle):
    """Applies the API baseline by authenticated user or anonymous IP."""

    def allow_request(self, request, view):
        limits = settings.SIGEO_RATE_LIMITS["global"]
        user = getattr(request, "user", None)
        if user and user.is_authenticated:
            dimension = "user"
            identity = f"user:{user.pk}"
        else:
            dimension = "ip"
            identity = f"ip:{get_client_ip(request)}"

        allowed, self._wait = _check_windows(
            "global",
            dimension,
            identity,
            limits.get(dimension, {}),
        )
        return allowed

    def wait(self):
        return self._wait


class ScopedUserRateThrottle(BaseThrottle):
    """Applies endpoint-scoped limits independently to authenticated users."""

    def allow_request(self, request, view):
        user = getattr(request, "user", None)
        scope = getattr(view, "rate_limit_scope", None)
        if not user or not user.is_authenticated or not scope:
            self._wait = None
            return True

        rates = settings.SIGEO_RATE_LIMITS.get(scope, {}).get("user", {})
        allowed, self._wait = _check_windows(
            scope,
            "user",
            f"user:{user.pk}",
            rates,
        )
        return allowed

    def wait(self):
        return self._wait


class ScopedIPRateThrottle(BaseThrottle):
    """Applies endpoint-scoped limits independently to the client IP."""

    def allow_request(self, request, view):
        scope = getattr(view, "rate_limit_scope", None)
        if not scope:
            self._wait = None
            return True

        rates = settings.SIGEO_RATE_LIMITS.get(scope, {}).get("ip", {})
        allowed, self._wait = _check_windows(
            scope,
            "ip",
            f"ip:{get_client_ip(request)}",
            rates,
        )
        return allowed

    def wait(self):
        return self._wait


class ScopedRateLimitMixin:
    """Adds independent user and IP dimensions on selected endpoint methods."""

    rate_limit_scope = None
    rate_limit_methods = None

    def get_throttles(self):
        throttles = super().get_throttles()
        if not self.rate_limit_scope:
            return throttles
        if self.rate_limit_methods and self.request.method not in self.rate_limit_methods:
            return throttles

        throttles.extend((ScopedUserRateThrottle(), ScopedIPRateThrottle()))
        return throttles
