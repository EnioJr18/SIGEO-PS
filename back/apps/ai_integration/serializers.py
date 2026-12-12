from rest_framework import serializers


MAX_CHAT_HISTORY_MESSAGES = 10
MAX_CHAT_HISTORY_INPUT_MESSAGES = 50
MAX_CHAT_HISTORY_MESSAGE_LENGTH = 1000
MAX_CHAT_HISTORY_TOTAL_LENGTH = 4000


class ChatHistoryMessageSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=("user", "assistant"))
    content = serializers.CharField(max_length=MAX_CHAT_HISTORY_MESSAGE_LENGTH)

    def to_internal_value(self, data):
        if isinstance(data, dict) and set(data) - set(self.fields):
            raise serializers.ValidationError("Histórico aceita somente papel e conteúdo.")
        return super().to_internal_value(data)


class ChatMessageSerializer(serializers.Serializer):
    message = serializers.CharField(required=True, max_length=MAX_CHAT_HISTORY_MESSAGE_LENGTH)
    history = serializers.ListField(
        child=ChatHistoryMessageSerializer(),
        required=False,
        default=list,
        allow_empty=True,
        max_length=MAX_CHAT_HISTORY_INPUT_MESSAGES,
    )

    def validate_history(self, value):
        recent = value[-MAX_CHAT_HISTORY_MESSAGES:]
        total_length = sum(len(item["content"]) for item in recent)
        while recent and total_length > MAX_CHAT_HISTORY_TOTAL_LENGTH:
            oldest = recent.pop(0)
            total_length -= len(oldest["content"])
        return recent

    def validate(self, attrs):
        unexpected = set(self.initial_data) - {"message", "history"}
        if unexpected:
            raise serializers.ValidationError(
                "Envie somente message e history; contexto de perfil e recomendações é obtido no servidor."
            )
        return attrs


class EventDescriptionSuggestionSerializer(serializers.Serializer):
    titulo = serializers.CharField(required=False, allow_blank=True, max_length=200)
    categoria = serializers.CharField(required=False, allow_blank=True, max_length=80)
    local = serializers.CharField(required=False, allow_blank=True, max_length=255)
    data = serializers.CharField(required=False, allow_blank=True, max_length=80)
    descricao_atual = serializers.CharField(required=False, allow_blank=True, max_length=1500)


class RecommendationExplanationRequestSerializer(serializers.Serializer):
    evento_id = serializers.IntegerField(min_value=1)

    def validate(self, attrs):
        unexpected = set(self.initial_data) - set(self.fields)
        if unexpected:
            raise serializers.ValidationError(
                "Envie somente o identificador do evento."
            )
        return attrs
