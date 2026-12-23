"""ORM queries shared by HTTP views; no external integration or AI scoring."""
import math
from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db.models import Avg, Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from .models import EventoSocial, Inscricao, AvaliacaoEvento


def impact_summary(user):
    hoje = timezone.now()
    eventos = EventoSocial.objects.all()
    if user.role != 'admin' or not user.is_staff:
        eventos = eventos.filter(organizador=user)
    inscricoes_confirmadas = Inscricao.objects.filter(evento__in=eventos, status='confirmada')
    avaliacoes = AvaliacaoEvento.objects.filter(evento__in=eventos)
    User = get_user_model()

    categorias = list(
        eventos.values('categoria')
        .annotate(total=Count('id'))
        .order_by('-total', 'categoria')
    )
    total_por_categoria = max([item['total'] for item in categorias], default=0)

    proximos_eventos = list(
        eventos.filter(data_hora__gte=hoje, cancelado=False)
        .order_by('data_hora')
        .values('id', 'titulo', 'categoria', 'data_hora', 'endereco_texto')[:5]
    )

    media_avaliacao = avaliacoes.aggregate(media=Avg('nota'))['media']

    return {
        'escopo': 'global' if user.role == 'admin' and user.is_staff else 'organizador',
        'total_projetos': eventos.count(),
        'total_inscricoes_confirmadas': inscricoes_confirmadas.count(),
        'participantes_unicos': inscricoes_confirmadas.values('participante').distinct().count(),
        'total_organizadores': User.objects.filter(role='organizador').count() if user.role == 'admin' and user.is_staff else 1,
        'eventos_realizados': eventos.filter(data_hora__lt=hoje, cancelado=False).count(),
        'proximos_eventos': proximos_eventos,
        'categorias': [
            {
                'categoria': item['categoria'] or 'outro',
                'total': item['total'],
                'percentual': round((item['total'] / total_por_categoria) * 100) if total_por_categoria else 0,
            }
            for item in categorias
        ],
        'media_avaliacao': round(media_avaliacao, 1) if media_avaliacao is not None else None,
        'total_avaliacoes': avaliacoes.count(),
    }


def filter_event_location(queryset, params):
    lat = params.get('lat')
    lon = params.get('lon')
    raio = params.get('raio')

    if any(value is not None for value in (lat, lon, raio)):
        if not all(value is not None and value.strip() for value in (lat, lon, raio)):
            raise ValidationError({'localizacao': 'Informe lat, lon e raio juntos.'})
        try:
            latitude, longitude, radius = (float(value) for value in (lat, lon, raio))
        except ValueError as exc:
            raise ValidationError({'localizacao': 'Informe valores numéricos para lat, lon e raio.'}) from exc
        if not all(math.isfinite(value) for value in (latitude, longitude, radius)):
            raise ValidationError({'localizacao': 'Informe valores finitos para lat, lon e raio.'})
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            raise ValidationError({'localizacao': 'Latitude ou longitude fora dos limites geográficos.'})
        if not 0 < radius <= 500:
            raise ValidationError({'raio': 'O raio deve ser maior que zero e no máximo 500 km.'})
        ponto_usuario = Point(longitude, latitude, srid=4326)
        queryset = queryset.filter(
            localizacao__distance_lte=(ponto_usuario, D(km=radius))
        )

    return queryset


def received_enrollments(user, event_id=None):
    evento_id = event_id
    eventos_autorizados = EventoSocial.objects.all()
    if user.role != 'admin':
        eventos_autorizados = eventos_autorizados.filter(organizador=user)

    inscricoes = Inscricao.objects.filter(
        evento__in=eventos_autorizados,
    ).select_related('participante', 'evento')
    if evento_id is not None:
        if (
            not evento_id.isascii()
            or not evento_id.isdecimal()
            or len(evento_id) > 19
            or int(evento_id) < 1
        ):
            raise ValidationError({'evento': 'Informe um ID de evento válido.'})
        evento = get_object_or_404(eventos_autorizados, pk=int(evento_id))
        return inscricoes.filter(evento=evento)

    return inscricoes
