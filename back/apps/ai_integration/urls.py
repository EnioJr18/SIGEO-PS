from django.urls import path
from .views import ChatBotView, EventDescriptionSuggestionView, RecommendationExplanationView

urlpatterns = [
    path('chat/', ChatBotView.as_view(), name='chatbot'),
    path('sugerir-descricao-evento/', EventDescriptionSuggestionView.as_view(), name='sugerir-descricao-evento'),
    path('explicar-recomendacao/', RecommendationExplanationView.as_view(), name='explicar-recomendacao'),
]
