import os
import sys
from pathlib import Path
import environ
from datetime import timedelta
from django.core.exceptions import ImproperlyConfigured
from .environment import allowed_hosts, signing_secret, validate_database, validate_redis

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
IS_TEST = os.environ.get('DJANGO_SETTINGS_MODULE') == 'sigeo_core.test_settings'
MODE = 'test' if IS_TEST else os.environ.get('SIGEO_ENV', 'development')
if MODE not in {'development', 'docker', 'test', 'production'} or (MODE == 'test' and not IS_TEST):
    raise ImproperlyConfigured('Modo SIGEO_ENV inválido.')
if MODE in {'development', 'docker'}:
    environ.Env.read_env(BASE_DIR / '.env')

PRODUCTION = MODE == 'production'
SIGEO_MAINTENANCE_MODE = env.bool('SIGEO_MAINTENANCE_MODE', default=False)
SECRET_KEY = signing_secret(env.str('SECRET_KEY', default=''), MODE)
DEBUG = env.bool('DEBUG', default=MODE in {'development', 'docker'})
if PRODUCTION and DEBUG:
    raise ImproperlyConfigured('DEBUG precisa estar desativado em produção.')
GEMINI_API_KEY = env('GEMINI_API_KEY', default='')
GEMINI_MODEL = env('GEMINI_MODEL', default='gemini-2.5-flash')
ALLOWED_HOSTS = allowed_hosts(env.list('ALLOWED_HOSTS', default=[]), MODE)

redis_host = 'redis' if MODE == 'docker' else '127.0.0.1'
redis_db = 2 if IS_TEST else 0
REDIS_URL = env.str('REDIS_URL', default='' if PRODUCTION else f'redis://{redis_host}:6379/{redis_db}')
validate_redis(REDIS_URL, MODE)

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': REDIS_URL,
        'KEY_PREFIX': 'sigeo:cache',
        'TIMEOUT': 300,
    },
    'ratelimit': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': REDIS_URL,
        'KEY_PREFIX': 'sigeo:ratelimit',
        'TIMEOUT': 300,
    },
    'geocoding': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': REDIS_URL,
        'KEY_PREFIX': 'sigeo:geocoding',
        'TIMEOUT': 86400,
    },
}

# Só ler X-Forwarded-For depois de configurar explicitamente a quantidade de
# proxies confiáveis da implantação. O padrão local usa REMOTE_ADDR.
RATE_LIMIT_TRUSTED_PROXY_HOPS = int(os.environ.get('RATE_LIMIT_TRUSTED_PROXY_HOPS', '0'))
NOMINATIM_USER_AGENT = os.environ.get('NOMINATIM_USER_AGENT', 'SIGEO-PS/2.0')

SIGEO_RATE_LIMITS = {
    'global': {
        'ip': {'minute': 120},
        'user': {'minute': 240},
    },
    'login': {'ip': {'minute': 5, 'hour': 30}},
    'register': {'ip': {'hour': 5}},
    'token_refresh': {'ip': {'hour': 60}},
    'ai_chat': {
        'user': {'minute': 5, 'day': 30},
        'ip': {'minute': 20, 'day': 120},
    },
    'ai_description': {
        'user': {'minute': 3, 'day': 15},
        'ip': {'minute': 12, 'day': 60},
    },
    'geocoding': {
        'user': {'minute': 10, 'hour': 60},
        'ip': {'minute': 30, 'hour': 300},
    },
    'event_write': {
        'user': {'minute': 20, 'hour': 100},
        'ip': {'minute': 60, 'hour': 300},
    },
    'enrollment': {
        'user': {'minute': 10, 'hour': 60},
        'ip': {'minute': 30, 'hour': 120},
    },
    'evaluation': {
        'user': {'minute': 10, 'hour': 60},
        'ip': {'minute': 30, 'hour': 120},
    },
    'profile_write': {
        'user': {'minute': 10, 'hour': 60},
        'ip': {'minute': 30, 'hour': 120},
    },
}

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'django.contrib.gis',
    'django_filters',
    'apps.users',
    'apps.events',
    'apps.impact',
    'apps.ai_integration',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'sigeo_core.maintenance.MaintenanceModeMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'sigeo_core.urls'
WSGI_APPLICATION = 'sigeo_core.wsgi.application'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

if IS_TEST:
    database_url = env.str(
        'SIGEO_TEST_DATABASE_URL',
        default='postgis://sigeo_dev:sigeo_local_dev_only@127.0.0.1:5432/sigeo_ps_test',
    )
elif PRODUCTION:
    database_url = env.str('DATABASE_URL')
else:
    database_host = 'db' if MODE == 'docker' else '127.0.0.1'
    database_url = env.str(
        'DATABASE_URL',
        default=f'postgis://sigeo_dev:sigeo_local_dev_only@{database_host}:5432/sigeo_ps',
    )

try:
    database_config = env.db_url_config(database_url)
except (ValueError, ImproperlyConfigured):
    raise ImproperlyConfigured('Configure uma URL PostgreSQL/PostGIS válida para este ambiente.') from None
if database_config.get('ENGINE') not in {'django.db.backends.postgresql', 'django.contrib.gis.db.backends.postgis'}:
    raise ImproperlyConfigured('O SIGEO-PS exige PostgreSQL/PostGIS.')
validate_database(database_config, MODE)
DATABASES = {'default': {**database_config, 'ENGINE': 'django.contrib.gis.db.backends.postgis'}}

LANGUAGE_CODE = 'pt-br'
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 10}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]
TIME_ZONE = 'America/Maceio'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


if os.name == 'nt':
    candidate_dirs = [Path(r'C:\OSGeo4W\bin')]
    candidate_dirs.extend(Path(r'C:\Program Files').glob('QGIS*\bin'))
    candidate_dirs.extend(Path(r'C:\Program Files').glob(r'QGIS*\apps\qgis\bin'))

    existing_dirs = [path for path in candidate_dirs if path.exists()]

    if existing_dirs and sys.version_info >= (3, 8):
        for path in existing_dirs:
            os.add_dll_directory(str(path))

    gdal_dll = next(
        (
            dll
            for path in existing_dirs
            for dll in path.glob('gdal*.dll')
            if dll.exists()
        ),
        None,
    )

    geos_dll = next(
        (
            dll
            for path in existing_dirs
            for dll in [path / 'geos_c.dll']
            if dll.exists()
        ),
        None,
    )

    if gdal_dll:
        GDAL_LIBRARY_PATH = str(gdal_dll)

    if geos_dll:
        GEOS_LIBRARY_PATH = str(geos_dll)

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'apps.users.jwt_auth.ClosureAwareJWTAuthentication',
    ),
    'DEFAULT_FILTER_BACKENDS': ['django_filters.rest_framework.DjangoFilterBackend'],
    'DEFAULT_THROTTLE_CLASSES': ['sigeo_core.throttling.GlobalRateThrottle'],
    'EXCEPTION_HANDLER': 'sigeo_core.exceptions.api_exception_handler',
}

AUTH_USER_MODEL = 'users.CustomUser'

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'AUTH_HEADER_NAME': 'HTTP_AUTHORIZATION',
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
    'AUTH_TOKEN_CLASSES': ('rest_framework_simplejwt.tokens.AccessToken',),
    'TOKEN_TYPE_CLAIM': 'token_type',
}

CORS_ALLOWED_ORIGINS = env.list('CORS_ALLOWED_ORIGINS', default=[] if PRODUCTION else [
    'http://localhost:5173', 'http://localhost:5174',
    'http://127.0.0.1:5173', 'http://127.0.0.1:5174',
])
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])
if PRODUCTION and any(
    not origin.startswith('https://') or '*' in origin
    for origin in [*CORS_ALLOWED_ORIGINS, *CSRF_TRUSTED_ORIGINS]
):
    raise ImproperlyConfigured('Origens de produção devem usar HTTPS e ser explícitas.')

# A autenticação usa JWT no cabeçalho Authorization; não há cookies cross-origin.
CORS_ALLOW_CREDENTIALS = False

SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_SECURE = PRODUCTION
CSRF_COOKIE_SECURE = PRODUCTION
SECURE_SSL_REDIRECT = PRODUCTION and env.bool('SECURE_SSL_REDIRECT', default=True)
SECURE_HSTS_SECONDS = env.int('SECURE_HSTS_SECONDS', default=0) if PRODUCTION else 0
if SECURE_HSTS_SECONDS < 0:
    raise ImproperlyConfigured('SECURE_HSTS_SECONDS deve ser não negativo.')
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
if PRODUCTION and env.bool('SIGEO_TRUST_PROXY_HTTPS', default=False):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')


# Configuração do GeoDjango para a nuvem (Railway/Deploy)
# Só sobrescreve se a variável de ambiente realmente existir na nuvem
_env_gdal = os.environ.get('GDAL_LIBRARY_PATH')
_env_geos = os.environ.get('GEOS_LIBRARY_PATH')

if _env_gdal:
    GDAL_LIBRARY_PATH = _env_gdal
if _env_geos:
    GEOS_LIBRARY_PATH = _env_geos
