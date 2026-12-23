from django.contrib.gis.geos import Point
from django.db import transaction
from rest_framework import serializers
from .models import AvaliacaoEvento, EventoSocial, Inscricao
from apps.events.services.enrollments import inscrever_participante, pode_avaliar_inscricao
from .geocoding import search_nominatim
from .demo import is_demo_event, preserve_demo_description, public_demo_description
from sigeo_core.normalization import normalize_string_list


def geocode_endereco(endereco):
    query = " ".join(endereco.split())
    if not query:
        raise serializers.ValidationError({'endereco': 'Informe um endereço válido.'})

    payload = search_nominatim(query, limit=1)

    if not payload:
        raise serializers.ValidationError({
            'endereco': 'Não encontramos esse endereço. Confira os dados e tente novamente.',
        })

    first_result = payload[0]

    try:
        longitude = float(first_result['lon'])
        latitude = float(first_result['lat'])
    except (KeyError, TypeError, ValueError):
        raise serializers.ValidationError({
            'endereco': 'O mapa retornou uma localização inválida. Tente outro endereço.',
        })

    endereco_normalizado = first_result.get('display_name') or endereco.strip()
    return endereco_normalizado, Point(longitude, latitude, srid=4326)


class RecommendedEventSerializer(serializers.ModelSerializer):
    demonstrativo = serializers.SerializerMethodField()

    def get_demonstrativo(self, obj):
        return is_demo_event(obj)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['descricao'] = public_demo_description(instance)
        return data

    class Meta:
        model = EventoSocial
        fields = [
            "id",
            "titulo",
            "descricao",
            "categoria",
            "data_hora",
            "endereco_texto",
            "vagas",
            "habilidades_desejadas",
            "demonstrativo",
        ]


class RecommendationResultSerializer(serializers.Serializer):
    evento = RecommendedEventSerializer(read_only=True)
    pontuacao = serializers.FloatField(allow_null=True)
    detalhamento = serializers.DictField()
    pesos_normalizados = serializers.DictField()
    justificativas = serializers.ListField(child=serializers.CharField())
    dimensoes_nao_avaliadas = serializers.ListField(child=serializers.CharField())

class EventoSocialSerializer(serializers.ModelSerializer):
    demonstrativo = serializers.SerializerMethodField()
    descricao = serializers.CharField(max_length=5000)
    endereco = serializers.CharField(required=False, allow_blank=True)
    link_comprovacao = serializers.URLField(required=False, allow_blank=True, allow_null=True)
    latitude = serializers.FloatField(write_only=True, required=False)
    longitude = serializers.FloatField(write_only=True, required=False)
    organizador = serializers.PrimaryKeyRelatedField(read_only=True)
    inscritos = serializers.SerializerMethodField()
    habilidades_desejadas = serializers.ListField(
        child=serializers.CharField(max_length=80),
        required=False,
        allow_empty=True,
        max_length=20,
    )

    class Meta:
        model = EventoSocial
        fields = [
            'id',
            'titulo',
            'descricao',
            'endereco',
            'categoria',
            'vagas',
            'inscritos',
            'data_hora',
            'localizacao',
            'endereco_texto',
            'link_comprovacao',
            'habilidades_desejadas',
            'criado_em',
            'organizador',
            'cancelado',
            'latitude',
            'longitude',
            'demonstrativo',
        ]
        read_only_fields = ['id', 'criado_em', 'cancelado', 'demonstrativo']
        extra_kwargs = {
            'localizacao': {'read_only': True},
        }

    def get_demonstrativo(self, obj):
        return is_demo_event(obj)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['descricao'] = public_demo_description(instance)
        return data

    def update(self, instance, validated_data):
        if 'descricao' in validated_data:
            validated_data['descricao'] = preserve_demo_description(instance, validated_data['descricao'])
        return super().update(instance, validated_data)

    def create(self, validated_data):
        endereco = validated_data.pop('endereco', '').strip()
        latitude = validated_data.pop('latitude', None)
        longitude = validated_data.pop('longitude', None)

        if endereco:
            endereco_normalizado, localizacao = geocode_endereco(endereco)
            validated_data['endereco'] = endereco_normalizado
            validated_data['localizacao'] = localizacao
        elif latitude is not None and longitude is not None:
            validated_data['endereco'] = ''
            validated_data['localizacao'] = Point(float(longitude), float(latitude), srid=4326)
        else:
            raise serializers.ValidationError({
                'endereco': 'Informe um endereço para publicar o evento.',
            })

        return super().create(validated_data)

    def validate_habilidades_desejadas(self, value):
        try:
            return normalize_string_list(value, max_items=20, max_length=80)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    @transaction.atomic
    def update(self, instance, validated_data):
        if 'vagas' in validated_data:
            instance = EventoSocial.objects.select_for_update().get(pk=instance.pk)
            inscricoes_confirmadas = Inscricao.objects.filter(
                evento=instance,
                status='confirmada',
            ).count()
            if validated_data['vagas'] < inscricoes_confirmadas:
                raise serializers.ValidationError({
                    'vagas': 'O número de vagas não pode ficar abaixo das inscrições confirmadas.'
                })

        endereco = validated_data.pop('endereco', '').strip()
        latitude = validated_data.pop('latitude', None)
        longitude = validated_data.pop('longitude', None)

        if endereco:
            endereco_normalizado, localizacao = geocode_endereco(endereco)
            validated_data['endereco'] = endereco_normalizado
            validated_data['localizacao'] = localizacao
        elif latitude is not None and longitude is not None:
            validated_data['endereco'] = instance.endereco
            validated_data['localizacao'] = Point(float(longitude), float(latitude), srid=4326)

        return super().update(instance, validated_data)
    
    def get_inscritos(self, obj):
        return obj.inscricoes_do_evento.filter(status='confirmada').count()

class InscricaoSerializer(serializers.ModelSerializer):
    participante = serializers.HiddenField(
        default=serializers.CurrentUserDefault()
    )
    # Trocamos para SerializerMethodField para termos controle total do que será enviado
    participante_nome = serializers.SerializerMethodField()
    participante_email = serializers.SerializerMethodField()

    evento_titulo = serializers.CharField(source='evento.titulo', read_only=True)
    evento_data = serializers.DateTimeField(source='evento.data_hora', read_only=True)
    pode_avaliar = serializers.SerializerMethodField()

    class Meta:
        model = Inscricao
        fields = ['id', 'evento', 'evento_titulo', 'evento_data', 'participante', 'participante_nome', 'participante_email', 'status', 'motivo_cancelamento', 'data_inscricao', 'pode_avaliar']
        read_only_fields = ['status', 'motivo_cancelamento', 'data_inscricao']
        
        validators = []

    # Se o usuário não tiver first_name, tentamos pegar o username. Se não tiver, chamamos de Voluntário Anônimo.
    def get_participante_nome(self, obj):
        return obj.participante.first_name or getattr(obj.participante, 'username', 'Voluntário Anônimo')

    def get_participante_email(self, obj):
        return obj.participante.email or "E-mail não cadastrado"

    def get_pode_avaliar(self, obj):
        request = self.context.get('request')
        return bool(request and request.user.pk == obj.participante_id and pode_avaliar_inscricao(obj))

    def create(self, validated_data):
        return inscrever_participante(
            evento_id=validated_data["evento"].pk,
            participante=validated_data["participante"],
        )


class AvaliacaoEventoSerializer(serializers.ModelSerializer):
    comentario = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    participante = serializers.HiddenField(default=serializers.CurrentUserDefault())

    class Meta:
        model = AvaliacaoEvento
        fields = ['id', 'evento', 'participante', 'nota', 'comentario', 'criado_em', 'atualizado_em']
        read_only_fields = ['id', 'evento', 'criado_em', 'atualizado_em']

    def validate_nota(self, value):
        raw_value = self.initial_data.get('nota')
        if type(raw_value) is not int:
            raise serializers.ValidationError('A nota deve ser um número inteiro de 1 a 5.')
        if value < 1 or value > 5:
            raise serializers.ValidationError('A nota deve estar entre 1 e 5.')
        return value
