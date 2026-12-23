"""Public AI use cases. Provider transport is isolated in client.py."""
from apps.ai_integration.services.chatbot import get_ai_response, build_chat_recommendations, is_recommendation_request
from apps.ai_integration.services.descriptions import get_event_description_suggestion, build_local_event_description_suggestion
from apps.ai_integration.services.exceptions import AIConfigurationError, AIEmptyResponseError, AIExternalServiceError, AIProviderUnavailableError
from apps.ai_integration.services.explanations import get_recommendation_explanation

__all__ = ['AIConfigurationError', 'AIEmptyResponseError', 'AIExternalServiceError', 'AIProviderUnavailableError', 'get_ai_response', 'get_event_description_suggestion', 'get_recommendation_explanation', 'build_chat_recommendations', 'is_recommendation_request', 'build_local_event_description_suggestion']
