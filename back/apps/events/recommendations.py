import unicodedata

from django.contrib.gis.db.models.functions import Distance
from django.db.models import Exists, OuterRef
from django.utils import timezone

from sigeo_core.domain_choices import EVENT_CATEGORY_CHOICES

from apps.events.models import EventoSocial, Inscricao
from apps.users.models import UserPreference


WEIGHTS = {
    "categorias": 35,
    "habilidades": 25,
    "disponibilidade": 20,
    "localizacao": 20,
}

WEEKDAY_BY_NUMBER = {
    0: "segunda",
    1: "terca",
    2: "quarta",
    3: "quinta",
    4: "sexta",
    5: "sabado",
    6: "domingo",
}

WEEKDAY_LABELS = {
    "segunda": "segunda-feira",
    "terca": "terça-feira",
    "quarta": "quarta-feira",
    "quinta": "quinta-feira",
    "sexta": "sexta-feira",
    "sabado": "sábado",
    "domingo": "domingo",
}

PERIOD_LABELS = {
    "manha": "manhã",
    "tarde": "tarde",
    "noite": "noite",
}

DIMENSION_LABELS = {
    "categorias": "categorias",
    "habilidades": "habilidades",
    "disponibilidade": "disponibilidade",
    "localizacao": "localização",
}


def normalize_comparison_text(value):
    decomposed = unicodedata.normalize("NFKD", str(value))
    without_accents = "".join(
        char for char in decomposed if not unicodedata.combining(char)
    )
    return " ".join(without_accents.casefold().split())


def _normalized_unique(values):
    normalized = {}
    for value in values or []:
        if not isinstance(value, str):
            continue
        label = " ".join(value.split())
        key = normalize_comparison_text(label)
        if key:
            normalized.setdefault(key, label)
    return normalized


def _get_eligible_events(participant, *, preferences):
    active_enrollment = Inscricao.objects.filter(
        evento_id=OuterRef("pk"),
        participante_id=participant.pk,
        status__in=("confirmada", "pendente"),
    )
    events = (
        EventoSocial.objects.filter(
            cancelado=False,
            data_hora__gt=timezone.now(),
        )
        .exclude(organizador_id=participant.pk)
        .annotate(tem_inscricao_ativa=Exists(active_enrollment))
        .filter(tem_inscricao_ativa=False)
    )

    if (
        preferences.localizacao_referencia is not None
        and preferences.raio_km is not None
    ):
        events = events.annotate(
            distancia_referencia=Distance(
                "localizacao",
                preferences.localizacao_referencia,
                spheroid=True,
            )
        )
    return events.order_by("data_hora", "pk")


def _category_score(preferences, event):
    valid_categories = {
        value for value, _label in EVENT_CATEGORY_CHOICES
    }
    if event.categoria not in valid_categories:
        return None, []
    selected = {
        value for value, _label in EVENT_CATEGORY_CHOICES
    }.intersection(preferences.categorias_interesse or [])
    if not selected:
        return None, []

    matched = event.categoria in selected
    if matched:
        label = event.get_categoria_display().casefold()
        return 100.0, [f"Categoria de interesse correspondente: {label}."]
    return 0.0, ["A categoria do evento não está entre as categorias de interesse informadas."]


def _skills_score(preferences, event):
    offered = _normalized_unique(preferences.habilidades)
    desired = _normalized_unique(event.habilidades_desejadas)
    if not offered or not desired:
        return None, []

    matched = [label for key, label in desired.items() if key in offered]
    score = (len(matched) / len(desired)) * 100
    rationale = (
        f"Você oferece {len(matched)} de {len(desired)} habilidades desejadas."
    )
    if matched:
        rationale += f" Correspondências: {', '.join(matched)}."
    return score, [rationale]


def _event_period(local_event_time):
    hour = local_event_time.hour
    if 5 <= hour < 12:
        return "manha"
    if 12 <= hour < 18:
        return "tarde"
    return "noite"


def _availability_score(preferences, event):
    selected_days = set(preferences.dias_disponiveis or [])
    selected_periods = set(preferences.periodos_disponiveis or [])
    if not selected_days and not selected_periods:
        return None, []

    event_time = timezone.localtime(event.data_hora)
    event_day = WEEKDAY_BY_NUMBER[event_time.weekday()]
    event_period = _event_period(event_time)
    checks = []
    justifications = []

    if selected_days:
        day_matches = event_day in selected_days
        checks.append(100.0 if day_matches else 0.0)
        day_label = WEEKDAY_LABELS[event_day]
        if day_matches:
            justifications.append(f"O evento ocorre em um dia de sua disponibilidade ({day_label}).")
        else:
            justifications.append("O dia do evento não está entre os dias disponíveis informados.")

    if selected_periods:
        period_matches = event_period in selected_periods
        checks.append(100.0 if period_matches else 0.0)
        period_label = PERIOD_LABELS[event_period]
        if period_matches:
            justifications.append(f"O evento acontece no período de sua disponibilidade ({period_label}).")
        else:
            justifications.append("O período do evento não está entre os períodos disponíveis informados.")

    return sum(checks) / len(checks), justifications


def _location_score(preferences, event):
    if (
        preferences.localizacao_referencia is None
        or preferences.raio_km is None
        or event.localizacao is None
    ):
        return None, [], None

    distance = event.distancia_referencia
    if distance is None:
        return None, [], None
    distance_km = distance.km
    within_radius = distance_km <= preferences.raio_km
    if within_radius:
        rationale = (
            f"O evento fica a {distance_km:.1f} km da localização aproximada, "
            f"dentro do raio de {preferences.raio_km} km."
        )
        return 100.0, [rationale], distance_km

    rationale = (
        f"O evento fica a {distance_km:.1f} km da localização aproximada, "
        f"fora do raio de {preferences.raio_km} km."
    )
    return 0.0, [rationale], distance_km


def _score_event(preferences, event):
    dimension_results = {
        "categorias": _category_score(preferences, event),
        "habilidades": _skills_score(preferences, event),
        "disponibilidade": _availability_score(preferences, event),
    }
    location_score, location_justifications, distance_km = _location_score(
        preferences, event
    )
    dimension_results["localizacao"] = (location_score, location_justifications)

    evaluated = {
        name: score
        for name, (score, _justifications) in dimension_results.items()
        if score is not None
    }
    total_weight = sum(WEIGHTS[name] for name in evaluated)
    if total_weight:
        final_score = sum(
            score * WEIGHTS[name] for name, score in evaluated.items()
        ) / total_weight
        normalized_weights = {
            name: round(WEIGHTS[name] * 100 / total_weight, 2)
            for name in evaluated
        }
    else:
        final_score = None
        normalized_weights = {}

    justifications = [
        message
        for _score, messages in dimension_results.values()
        for message in messages
    ]
    not_evaluated = [
        DIMENSION_LABELS[name]
        for name, (score, _messages) in dimension_results.items()
        if score is None
    ]

    return {
        "evento": event,
        "pontuacao": round(final_score, 2) if final_score is not None else None,
        "detalhamento": {
            name: round(score, 2) if score is not None else None
            for name, (score, _messages) in dimension_results.items()
        },
        "pesos_normalizados": normalized_weights,
        "justificativas": justifications,
        "dimensoes_nao_avaliadas": not_evaluated,
        "_pontuacao_ordem": final_score,
        "_distancia_km": distance_km,
    }


def calcular_recomendacoes(participante):
    preferences = UserPreference.objects.filter(user=participante).first()
    if preferences is None:
        return {
            "estado": "sem_preferencias",
            "personalizacao_ativa": False,
            "mensagem": "Cadastre suas preferências para calcular compatibilidades.",
            "resultados": [],
        }

    if not preferences.personalizacao_ativa:
        return {
            "estado": "personalizacao_desativada",
            "personalizacao_ativa": False,
            "mensagem": "Ative a personalização nas suas preferências para ver compatibilidades.",
            "resultados": [],
        }

    valid_categories = {
        value for value, _label in EVENT_CATEGORY_CHOICES
    }.intersection(preferences.categorias_interesse or [])
    has_comparable_preferences = bool(
        valid_categories
        or _normalized_unique(preferences.habilidades)
        or preferences.dias_disponiveis
        or preferences.periodos_disponiveis
        or (
            preferences.localizacao_referencia is not None
            and preferences.raio_km is not None
        )
    )
    if not has_comparable_preferences:
        return {
            "estado": "criterios_insuficientes",
            "personalizacao_ativa": True,
            "mensagem": "Ainda não há critérios comparáveis suficientes para calcular compatibilidades.",
            "resultados": [],
        }

    results = [
        _score_event(preferences, event)
        for event in _get_eligible_events(participante, preferences=preferences)
    ]
    results.sort(
        key=lambda item: (
            item["_pontuacao_ordem"] is None,
            -(item["_pontuacao_ordem"] or 0),
            item["evento"].data_hora,
            item["evento"].pk,
        )
    )

    return {
        "estado": "ok" if results else "sem_eventos_elegiveis",
        "personalizacao_ativa": True,
        "mensagem": (
            "Compatibilidades calculadas com base nas suas preferências."
            if results
            else "Não há eventos elegíveis no momento."
        ),
        "resultados": results,
    }
