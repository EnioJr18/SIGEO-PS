"""Stable enrollment service interface."""
from apps.events.services.enrollments import (
    pode_avaliar_inscricao,
    inscrever_participante,
    cancelar_inscricao,
    CONFIRMADA,
    PENDENTE,
    CANCELADA,
)

__all__ = ['pode_avaliar_inscricao', 'inscrever_participante', 'cancelar_inscricao', 'CONFIRMADA', 'PENDENTE', 'CANCELADA']
