"""Client responsibilities for the Gemini integration."""
from django.conf import settings
from google import genai
from google.genai import errors
from google.genai import types
import os
from apps.ai_integration.services.exceptions import AIConfigurationError, AIEmptyResponseError, AIExternalServiceError, AIProviderUnavailableError


def _get_api_key():
    api_key = (
        getattr(settings, "GEMINI_API_KEY", "")
        or os.environ.get("GEMINI_API_KEY", "")
    ).strip()

    if not api_key:
        raise AIConfigurationError("GEMINI_API_KEY ausente ou vazia.")

    return api_key

def _get_model_name():
    return (
        getattr(settings, "GEMINI_MODEL", "")
        or os.environ.get("GEMINI_MODEL", "")
        or "gemini-2.5-flash"
    ).strip()

def _generate_content(prompt, *, system_instruction=None, max_output_tokens=450, temperature=0.6):
    client = genai.Client(
        api_key=_get_api_key(),
        http_options=types.HttpOptions(timeout=30000),
    )

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
    )

    try:
        response = client.models.generate_content(
            model=_get_model_name(),
            contents=prompt,
            config=config,
        )
    except errors.APIError as exc:
        status_code = getattr(exc, "status_code", None) or getattr(exc, "status", None)

        if status_code == 404:
            raise AIConfigurationError(
                f"Modelo Gemini indisponível ou inválido: {_get_model_name()}."
            ) from exc

        if status_code in (401, 403, 429, 500, 503, 504, "UNAVAILABLE", "RESOURCE_EXHAUSTED", "PERMISSION_DENIED"):
            raise AIProviderUnavailableError(
                f"Gemini indisponível para esta chave ou quota. Status: {status_code}."
            ) from exc

        raise AIExternalServiceError(
            f"Falha externa do Gemini. Status: {status_code or 'desconhecido'}."
        ) from exc
    finally:
        client.close()

    return _extract_response_text(response)

def _extract_response_text(response):
    try:
        text = getattr(response, "text", "")
    except Exception as exc:
        raise AIEmptyResponseError("Resposta da IA sem texto disponível.") from exc

    text = (text or "").strip()

    if not text:
        raise AIEmptyResponseError("Resposta da IA vazia ou bloqueada.")

    return text
