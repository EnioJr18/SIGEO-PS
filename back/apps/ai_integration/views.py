import logging

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from .serializers import (
    ChatMessageSerializer,
    EventDescriptionSuggestionSerializer,
    RecommendationExplanationRequestSerializer,
)
from .services import (
    AIConfigurationError,
    AIEmptyResponseError,
    AIExternalServiceError,
    AIProviderUnavailableError,
    get_ai_response,
    get_event_description_suggestion,
    get_recommendation_explanation,
    build_chat_recommendations,
    is_recommendation_request,
)
from apps.users.permissions import IsCommonParticipant, IsOrganizerOrAdmin
from apps.events.recommendations import calcular_recomendacoes
from sigeo_core.throttling import ScopedRateLimitMixin

logger = logging.getLogger(__name__)

class ChatBotView(ScopedRateLimitMixin, APIView):
    permission_classes = [AllowAny] 
    rate_limit_scope = "ai_chat"

    def post(self, request):
        serializer = ChatMessageSerializer(data=request.data)
        
        if serializer.is_valid():
            user_message = serializer.validated_data['message']
            history = serializer.validated_data.get("history", [])
            recommendation_context = None
            recommendations = []

            if is_recommendation_request(user_message, history):
                if request.user.is_authenticated and request.user.role == "comum":
                    recommendation_data = calcular_recomendacoes(request.user)
                    recommendations = build_chat_recommendations(recommendation_data)
                    recommendation_context = {
                        "estado": recommendation_data["estado"],
                        "personalizacao_ativa": recommendation_data["personalizacao_ativa"],
                        "recomendacoes": recommendations,
                    }
                else:
                    recommendation_context = {
                        "estado": "autenticacao_necessaria",
                        "personalizacao_ativa": False,
                        "recomendacoes": [],
                    }

            bot_result = get_ai_response(
                user_message,
                history=history,
                recommendation_context=recommendation_context,
            )
            if isinstance(bot_result, str):
                bot_result = {"response": bot_result, "origem": "fallback"}
            return Response(
                {
                    "response": bot_result["response"],
                    "origem": bot_result["origem"],
                    "recomendacoes": recommendations,
                },
                status=status.HTTP_200_OK,
            )
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class EventDescriptionSuggestionView(ScopedRateLimitMixin, APIView):
    permission_classes = [IsOrganizerOrAdmin]
    rate_limit_scope = "ai_description"

    def post(self, request):
        serializer = EventDescriptionSuggestionSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                {
                    'detail': 'Dados inválidos para gerar a sugestão.',
                    'errors': serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            suggestion_result = get_event_description_suggestion(serializer.validated_data)
        except AIConfigurationError as exc:
            logger.warning(
                "IA indisponível na etapa configuracao: %s: %s",
                type(exc).__name__,
                exc,
            )
            return Response(
                {
                    'detail': (
                        'Serviço de IA indisponível no momento. '
                        'Verifique a configuração da chave Gemini.'
                    )
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except AIEmptyResponseError as exc:
            logger.warning(
                "IA indisponível na etapa resposta: %s: %s",
                type(exc).__name__,
                exc,
            )
            return Response(
                {
                    'detail': (
                        'A IA não retornou uma sugestão utilizável agora. '
                        'Você ainda pode preencher a descrição manualmente.'
                    )
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except AIProviderUnavailableError as exc:
            logger.exception(
                "IA indisponível na etapa provedor_gemini: %s: %s",
                type(exc).__name__,
                exc,
            )
            return Response(
                {
                    'detail': (
                        'Serviço de IA indisponível no momento. '
                        'Você ainda pode preencher a descrição manualmente.'
                    )
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except AIExternalServiceError as exc:
            logger.exception(
                "Erro ao gerar sugestão de descrição com IA na etapa chamada_gemini: %s: %s",
                type(exc).__name__,
                exc,
            )
            return Response(
                {'detail': 'Não foi possível gerar a sugestão agora. Tente novamente em instantes.'},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except Exception as exc:
            logger.exception(
                "Erro inesperado ao gerar sugestão de descrição com IA na etapa endpoint: %s: %s",
                type(exc).__name__,
                exc,
            )
            return Response(
                {
                    'detail': (
                        'Não foi possível gerar a sugestão agora. '
                        'Você ainda pode preencher a descrição manualmente.'
                    )
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )

        response_data = {'sugestao': suggestion_result['sugestao']}

        if suggestion_result.get('fonte') == 'fallback':
            response_data['fonte'] = 'fallback'

        return Response(response_data, status=status.HTTP_200_OK)


class RecommendationExplanationView(ScopedRateLimitMixin, APIView):
    permission_classes = [IsCommonParticipant]
    rate_limit_scope = "ai_chat"
    rate_limit_methods = {"POST"}

    def post(self, request):
        serializer = RecommendationExplanationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        recommendation_data = calcular_recomendacoes(request.user)
        if recommendation_data["estado"] in {
            "sem_preferencias",
            "personalizacao_desativada",
        }:
            return Response(
                {"detail": "Ative a personalização nas suas preferências para solicitar explicações."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if recommendation_data["estado"] == "criterios_insuficientes":
            return Response(
                {"detail": "Cadastre critérios comparáveis antes de solicitar uma explicação."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        event_id = serializer.validated_data["evento_id"]
        result = next(
            (
                item
                for item in recommendation_data["resultados"]
                if item["evento"].pk == event_id
            ),
            None,
        )
        if result is None:
            return Response(
                {"detail": "Evento não encontrado entre as recomendações elegíveis."},
                status=status.HTTP_404_NOT_FOUND,
            )

        event = result["evento"]
        explanation = get_recommendation_explanation(
            event_data={
                "titulo": event.titulo,
                "categoria": event.get_categoria_display(),
            },
            recommendation=result,
        )
        return Response(
            {
                "evento_id": event.pk,
                "evento": {
                    "titulo": event.titulo,
                    "categoria": event.categoria,
                },
                "pontuacao": result["pontuacao"],
                "detalhamento": result["detalhamento"],
                "explicacao": explanation["explicacao"],
                "origem": explanation["origem"],
            },
            status=status.HTTP_200_OK,
        )
