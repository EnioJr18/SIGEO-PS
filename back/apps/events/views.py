from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Avg, Count
from django.utils import timezone
from rest_framework import generics, filters, status
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from .models import AvaliacaoEvento, EventoSocial, Inscricao
from .serializers import (
    AvaliacaoEventoSerializer,
    EventoSocialSerializer,
    InscricaoSerializer,
    RecommendationResultSerializer,
)
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from rest_framework.exceptions import PermissionDenied, ValidationError
import math
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from apps.users.permissions import (
    IsCommonParticipant,
    IsEventOwnerOrAdmin,
    IsOrganizerAdminOrReadOnly,
    IsOrganizerOrAdmin,
)
from .services import cancelar_inscricao, pode_avaliar_inscricao
from sigeo_core.throttling import ScopedRateLimitMixin
from .geocoding import search_nominatim
from .recommendations import calcular_recomendacoes


class GeocodificarEnderecoView(ScopedRateLimitMixin, APIView):
    permission_classes = []
    rate_limit_scope = "geocoding"

    def get(self, request):
        query = (request.query_params.get('q') or '').strip()

        if len(query) < 3:
            return Response([])

        payload = search_nominatim(query, limit=5)

        suggestions = []
        for item in payload if isinstance(payload, list) else []:
            label = item.get('display_name') or item.get('name') or ''

            try:
                latitude = float(item.get('lat'))
                longitude = float(item.get('lon'))
            except (TypeError, ValueError):
                continue

            if not label:
                continue

            suggestions.append({
                'label': label,
                'latitude': latitude,
                'longitude': longitude,
            })

        return Response(suggestions)


class EventoSocialListCreateView(ScopedRateLimitMixin, generics.ListCreateAPIView):
    queryset = EventoSocial.objects.all()
    serializer_class = EventoSocialSerializer
    permission_classes = [IsOrganizerAdminOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['categoria']
    search_fields = ['titulo', 'descricao']
    ordering_fields = ['data_hora', 'criado_em']
    rate_limit_scope = "event_write"
    rate_limit_methods = {"POST"}

    @transaction.atomic
    def perform_create(self, serializer):
        owner = get_user_model().objects.select_for_update().get(pk=self.request.user.pk)
        if not owner.is_active:
            raise PermissionDenied("Conta desativada.")
        serializer.save(organizador=self.request.user)

    def get_queryset(self):
        queryset = super().get_queryset()

        lat = self.request.query_params.get('lat')
        lon = self.request.query_params.get('lon')
        raio = self.request.query_params.get('raio')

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
        


class EventoSocialDetailView(ScopedRateLimitMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = EventoSocial.objects.all()
    serializer_class = EventoSocialSerializer
    permission_classes = [IsEventOwnerOrAdmin]
    rate_limit_scope = "event_write"
    rate_limit_methods = {"PUT", "PATCH", "DELETE"}

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        # O serviço de inscrições usa o mesmo bloqueio do evento.
        self.queryset = EventoSocial.objects.select_for_update()
        evento = self.get_object()
        if (
            Inscricao.objects.filter(evento=evento).exists()
            or AvaliacaoEvento.objects.filter(evento=evento).exists()
        ):
            return Response(
                {
                    "code": "event_deletion_conflict",
                    "detail": "Este projeto possui inscrições ou avaliações e não pode ser excluído.",
                },
                status=status.HTTP_409_CONFLICT,
            )
        self.perform_destroy(evento)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EventosRecomendadosView(ScopedRateLimitMixin, APIView):
    permission_classes = [IsAuthenticated, IsCommonParticipant]

    def get(self, request):
        recommendation_data = calcular_recomendacoes(request.user)
        recommendation_data["resultados"] = RecommendationResultSerializer(
            recommendation_data["resultados"],
            many=True,
        ).data
        return Response(recommendation_data)


class InscreverEventoView(ScopedRateLimitMixin, APIView):
    permission_classes = [IsCommonParticipant]
    rate_limit_scope = "enrollment"
    rate_limit_methods = {"POST"}

    def post(self, request):
        # Tenta pegar o ID do evento que o React enviou no pacote (suporta 'evento' ou 'evento_id')
        evento_id = request.data.get('evento') or request.data.get('evento_id')
        
        if not evento_id:
            return Response({"error": "ID do evento não fornecido no corpo da requisição."}, status=status.HTTP_400_BAD_REQUEST)
        
        # Retain the existing 404 response for an unknown event ID.
        evento = get_object_or_404(EventoSocial, id=evento_id)
        serializer = InscricaoSerializer(
            data={"evento": evento.pk},
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        inscricao = serializer.save(participante=request.user)

        mensagem = (
            "Inscrição confirmada com sucesso!"
            if inscricao.status == "confirmada"
            else "Você entrou na lista de espera."
        )
        return Response(
            {
                "mensagem": mensagem,
                "status": inscricao.status,
                "inscricao": InscricaoSerializer(inscricao).data,
            },
            status=status.HTTP_201_CREATED,
        )

class MinhasInscricoesView(generics.ListAPIView):
    serializer_class = InscricaoSerializer
    permission_classes = [IsCommonParticipant]

    def get_queryset(self):
        return Inscricao.objects.filter(participante=self.request.user).select_related('evento', 'participante')
    

class CancelarInscricaoView(ScopedRateLimitMixin, APIView):
    permission_classes = [IsCommonParticipant]
    rate_limit_scope = "enrollment"
    rate_limit_methods = {"DELETE"}

    def delete(self, request, evento_id):
        inscricao, promovida = cancelar_inscricao(
            evento_id=evento_id,
            participante=request.user,
        )

        return Response(
            {
                "mensagem": "Inscrição cancelada com sucesso!",
                "status": inscricao.status,
                "promovida": {"status": promovida.status} if promovida else None,
            },
            status=status.HTTP_200_OK,
        )
    

class InscricoesRecebidasView(generics.ListAPIView):
    serializer_class = InscricaoSerializer
    permission_classes = [IsOrganizerOrAdmin]

    def get_queryset(self):
        evento_id = self.request.query_params.get('evento')
        eventos_autorizados = EventoSocial.objects.all()
        if self.request.user.role != 'admin':
            eventos_autorizados = eventos_autorizados.filter(organizador=self.request.user)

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


class AvaliarEventoView(ScopedRateLimitMixin, APIView):
    permission_classes = [IsCommonParticipant]
    rate_limit_scope = "evaluation"

    @transaction.atomic
    def post(self, request, evento_id):
        if not get_user_model().objects.select_for_update().get(pk=request.user.pk).is_active:
            raise PermissionDenied("Conta desativada.")
        evento = get_object_or_404(EventoSocial, id=evento_id)
        inscricao = Inscricao.objects.filter(
            evento=evento,
            participante=request.user,
        ).first()

        if not inscricao or not pode_avaliar_inscricao(inscricao):
            return Response(
                {"detail": "Só é possível avaliar projetos realizados, não cancelados e com inscrição confirmada."},
                status=status.HTTP_403_FORBIDDEN,
            )

        avaliacao = AvaliacaoEvento.objects.filter(
            evento=evento,
            participante=request.user,
        ).first()

        serializer = AvaliacaoEventoSerializer(
            avaliacao,
            data={**request.data, 'evento': evento.id},
            context={'request': request},
            partial=bool(avaliacao),
        )
        serializer.is_valid(raise_exception=True)
        serializer.save(evento=evento, participante=request.user)

        response_status = status.HTTP_200_OK if avaliacao else status.HTTP_201_CREATED
        return Response(serializer.data, status=response_status)


class MinhasAvaliacoesView(generics.ListAPIView):
    serializer_class = AvaliacaoEventoSerializer
    permission_classes = [IsCommonParticipant]

    def get_queryset(self):
        return AvaliacaoEvento.objects.filter(participante=self.request.user).order_by('-criado_em')


class ImpactoSocialView(APIView):
    permission_classes = [IsOrganizerOrAdmin]

    def get(self, request):
        hoje = timezone.now()
        eventos = EventoSocial.objects.all()
        if request.user.role != 'admin' or not request.user.is_staff:
            eventos = eventos.filter(organizador=request.user)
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

        return Response({
            'escopo': 'global' if request.user.role == 'admin' and request.user.is_staff else 'organizador',
            'total_projetos': eventos.count(),
            'total_inscricoes_confirmadas': inscricoes_confirmadas.count(),
            'participantes_unicos': inscricoes_confirmadas.values('participante').distinct().count(),
            'total_organizadores': User.objects.filter(role='organizador').count() if request.user.role == 'admin' and request.user.is_staff else 1,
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
        })
    
