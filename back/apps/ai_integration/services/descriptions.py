"""Descriptions responsibilities for the Gemini integration."""
import re
from apps.ai_integration.services.client import _generate_content
from apps.ai_integration.services.exceptions import AIConfigurationError, AIEmptyResponseError, AIExternalServiceError, AIProviderUnavailableError

import logging
logger = logging.getLogger(__name__)


TRAILING_DANGLING_TERMS = {
    "a",
    "ao",
    "aos",
    "as",
    "com",
    "da",
    "das",
    "de",
    "do",
    "dos",
    "e",
    "em",
    "na",
    "nas",
    "no",
    "nos",
    "o",
    "os",
    "para",
    "pela",
    "pelas",
    "pelo",
    "pelos",
    "por",
}

MAX_RECOMMENDATION_EXPLANATION_LENGTH = 500

def _normalize_sentence(value):
    value = " ".join(str(value or "").split()).strip(" ,;:-")
    if not value:
        return ""

    if value[-1] not in ".!?":
        value = f"{value}."

    return value

def _format_optional_details(local, data_evento):
    if local and data_evento:
        return f"em {local}, no dia {data_evento}"

    if local:
        return f"em {local}"

    if data_evento:
        return f"no dia {data_evento}"

    return ""

def _format_proposal_sentence(event_details, category_text):
    if event_details:
        return (
            f"A proposta {event_details} busca fortalecer a participação da comunidade{category_text}, "
            "mantendo um tom acolhedor e organizado"
        )

    return (
        f"A proposta busca fortalecer a participação da comunidade{category_text}, "
        "mantendo um tom acolhedor e organizado"
    )

def _format_activity_sentence(event_details):
    if not event_details:
        return "A atividade busca facilitar o acesso da população a informações e oportunidades importantes"

    return (
        f"A atividade será realizada {event_details}, buscando facilitar o acesso da população "
        "a informações e oportunidades importantes"
    )

def _format_category_text(categoria):
    if not categoria:
        return ""

    return f" na área de {categoria}"

def build_local_event_description_suggestion(data):
    titulo = data.get('titulo') or 'Projeto social'
    categoria = data.get('categoria') or ''
    local = data.get('local') or ''
    data_evento = data.get('data') or ''
    descricao_atual = data.get('descricao_atual') or ''

    current_description = _clean_description_text(descricao_atual)
    event_details = _format_optional_details(local, data_evento)
    category_text = _format_category_text(categoria)

    if current_description:
        first_sentence = _normalize_sentence(current_description)
        second_sentence = _normalize_sentence(_format_proposal_sentence(event_details, category_text))
        suggestion = f"{first_sentence} {second_sentence}"
    else:
        first_sentence = _normalize_sentence(
            f"O {titulo} é uma iniciativa social{category_text} voltada a aproximar a comunidade de ações de cuidado, orientação e apoio"
        )
        second_sentence = _normalize_sentence(_format_activity_sentence(event_details))
        third_sentence = _normalize_sentence(
            "Participe e contribua para fortalecer uma rede de cuidado, prevenção e apoio social"
        )
        suggestion = f"{first_sentence} {second_sentence} {third_sentence}"

    suggestion = _finalize_description_text(suggestion)

    if _looks_truncated(suggestion):
        raise AIEmptyResponseError("Fallback local gerou uma sugestão incompleta.")

    return suggestion

def _clean_description_text(text):
    text = text.strip()
    text = re.sub(r"^```(?:\w+)?\s*|\s*```$", "", text).strip()
    text = re.sub(r"^(?:descri[cç][aã]o(?: final)?|sugest[aã]o)\s*:\s*", "", text, flags=re.IGNORECASE)
    text = text.strip(" \t\r\n\"'“”‘’")
    text = re.sub(r"[*_`#]+", "", text)
    text = re.sub(r"(?m)^\s*[-•]\s+", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    paragraphs = [
        " ".join(paragraph.split())
        for paragraph in re.split(r"\n\s*\n", text)
        if paragraph.strip()
    ]
    return "\n\n".join(paragraphs).strip()

def _looks_truncated(text):
    text = _clean_description_text(text)

    if not text:
        return True

    if text.endswith(("...", "…")):
        return True

    if text[-1] not in ".!?":
        return True

    words = re.findall(r"[A-Za-zÀ-ÿ]+", text.rstrip(".!?").lower())
    if words and words[-1] in TRAILING_DANGLING_TERMS:
        return True

    return False

def _finalize_description_text(text):
    text = _clean_description_text(text)

    if not text:
        raise AIEmptyResponseError("Resposta da IA vazia após limpeza.")

    if _looks_truncated(text):
        raise AIEmptyResponseError("Resposta da IA parece incompleta ou truncada.")

    return text

def get_event_description_suggestion(data):
    titulo = data.get('titulo') or 'Não informado'
    categoria = data.get('categoria') or 'Não informada'
    local = data.get('local') or 'Não informado'
    data_evento = data.get('data') or 'Não informada'
    descricao_atual = data.get('descricao_atual') or ''

    prompt = (
        "Você é um redator para uma plataforma de projetos sociais.\n\n"
        "Escreva uma descrição completa para o evento abaixo.\n\n"
        "Regras obrigatórias:\n"
        "- Escreva em português do Brasil.\n"
        "- Retorne apenas a descrição final.\n"
        "- Não use título.\n"
        "- Não use markdown.\n"
        "- Não use lista.\n"
        "- Não use aspas.\n"
        "- Não invente dados que não foram informados.\n"
        "- Não termine a resposta com frase incompleta.\n"
        "- O texto deve ter entre 2 e 4 frases completas.\n"
        "- O texto deve ter entre 300 e 600 caracteres.\n"
        "- Use tom humano, claro, acolhedor e profissional.\n"
        "- Se a descrição atual existir, melhore mantendo a intenção original.\n"
        "- Se não existir descrição atual, crie uma descrição usando apenas os dados disponíveis.\n"
        "- Não escreva em primeira pessoa e não use expressões como 'nosso', 'nossa' ou 'nossa equipe'.\n"
        "- Não cite especialistas, consultas, atendimentos, procedimentos, gratuidade, brindes ou serviços específicos se isso não estiver nos dados.\n"
        "- Quando o título indicar um tema, fale sobre o objetivo social de forma geral sem afirmar como o serviço será executado.\n\n"
        "Dados:\n"
        f"Título: {titulo}\n"
        f"Categoria: {categoria}\n"
        f"Local: {local}\n"
        f"Data: {data_evento}\n"
        f"Descrição atual: {descricao_atual or 'Não informada'}\n\n"
        "Antes de responder, revise se a última frase está completa. "
        "Se estiver cortada, reescreva de forma mais curta."
    )

    try:
        suggestion = _generate_content(prompt, max_output_tokens=500, temperature=0.5)

        if _looks_truncated(suggestion):
            suggestion = _generate_content(
                f"{prompt}\n\nReescreva a descrição em 2 frases completas, sem cortar a última frase.",
                max_output_tokens=500,
                temperature=0.4,
            )

        return {
            'sugestao': _finalize_description_text(suggestion),
            'fonte': 'gemini',
        }
    except (AIEmptyResponseError, AIProviderUnavailableError, AIExternalServiceError) as exc:
        logger.warning(
            "Fallback local usado na sugestão de descrição; tipo=%s",
            type(exc).__name__,
        )

        try:
            return {
                'sugestao': build_local_event_description_suggestion(data),
                'fonte': 'fallback',
            }
        except Exception as fallback_exc:
            raise AIEmptyResponseError("Não foi possível gerar sugestão local.") from fallback_exc
    except AIConfigurationError:
        raise
    except Exception as exc:
        raise AIExternalServiceError("Falha externa ao chamar Gemini.") from exc
