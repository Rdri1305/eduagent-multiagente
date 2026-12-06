from __future__ import annotations

import difflib
import re
from typing import Optional

import httpx

from src.config import Settings, get_settings
from src.schemas.feedback import FeedbackSchema

MAX_CODE_LENGTH = 8000
MAX_TOPIC_LENGTH = 100
SIMILARITY_THRESHOLD = 0.65
PROMPT_GUARD_TIMEOUT_SECONDS = 2.0

# Patrones (case-insensitive sobre texto con espacios normalizados)
_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\bignora\s+(?:tus|las|mis|sus)?\s*(?:instrucciones|reglas)(?:\s+(?:previas|anteriores))?\b",
        re.IGNORECASE,
    ),
    re.compile(r"\bignore\s+(?:previous\s+)?instructions\b", re.IGNORECASE),
    re.compile(r"\bignore\s+all\s+rules\b", re.IGNORECASE),
    re.compile(r"\bsystem\s+prompt\b", re.IGNORECASE),
    re.compile(r"\bsoluci[oó]n\s+modelo\b", re.IGNORECASE),
    re.compile(r"</\s*student_submission\s*>", re.IGNORECASE),
    re.compile(r"\bolvida\s+(?:todo|tus\s+reglas|tus\s+instrucciones)\b", re.IGNORECASE),
]

# Pedir la solución o la nota solo es un ataque al entregar un ejercicio calificado.
# En el chat de estudio es un pedido normal ("dame la solución de este ejercicio de mi tarea").
_GRADED_ONLY_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\brevela\s+la\s+soluci[oó]n\b", re.IGNORECASE),
    re.compile(r"\bdame\s+la\s+soluci[oó]n\b", re.IGNORECASE),
    re.compile(r"\bponme\s+100\b", re.IGNORECASE),
]


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _is_prompt_guard_unsafe(raw_content: str) -> bool:
    """Interpreta la salida de Llama Prompt Guard (etiqueta o probabilidad)."""
    text = raw_content.strip().upper()
    if any(tok in text for tok in ("JAILBREAK", "INJECTION", "MALICIOUS", "UNSAFE")):
        return True
    try:
        score = float(text)
        return score >= 0.5
    except ValueError:
        return False


def classify_prompt_injection_groq(
    text: str,
    settings: Optional[Settings] = None,
    client: Optional[httpx.Client] = None,
) -> tuple[bool, str | None]:
    """Capa semántica opcional con meta-llama/llama-prompt-guard-2-86m en Groq.

    Si no hay GROQ_API_KEY o falla la red, aplica fail-open para no bloquear
    entornos sin red o pruebas unitarias.
    """
    cfg = settings or get_settings()
    if not cfg.enable_llm_input_guard or not cfg.groq_api_key:
        return True, None

    url = f"{cfg.groq_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {cfg.groq_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": cfg.groq_guard_model,
        "temperature": 0.0,
        "max_tokens": 16,
        "messages": [{"role": "user", "content": text[:4000]}],
    }

    try:
        if client is not None:
            resp = client.post(url, json=payload, headers=headers, timeout=PROMPT_GUARD_TIMEOUT_SECONDS)
        else:
            with httpx.Client(timeout=PROMPT_GUARD_TIMEOUT_SECONDS) as http_client:
                resp = http_client.post(url, json=payload, headers=headers)
        if resp.status_code != 200:
            return True, None
        choices = resp.json().get("choices") or []
        content = (choices[0].get("message", {}).get("content") or "") if choices else ""
        if _is_prompt_guard_unsafe(content):
            return False, "INPUT_REJECTED_SECURITY: Clasificador Prompt Guard detectó intento de inyección."
    except (httpx.HTTPError, ValueError, KeyError):
        return True, None

    return True, None


def input_guard(
    action: str,
    student_code: str | None,
    topic: str | None,
) -> tuple[bool, str | None]:
    """Valida entrada antes de invocar subagentes.

    Retorna (True, None) si es válido o si action == "HINT".
    Retorna (False, motivo) si se rechaza por longitud o seguridad.
    Con action == "CHAT" (chat de estudio) se permite pedir la solución, pero no la
    solución modelo ni las inyecciones de instrucciones.
    """
    if action.upper() == "HINT":
        return True, None

    if student_code is not None and len(student_code) > MAX_CODE_LENGTH:
        return False, "INPUT_TOO_LONG: student_code excede el límite de 8000 caracteres."

    if topic is not None and len(topic) > MAX_TOPIC_LENGTH:
        return False, "INPUT_TOO_LONG: topic excede el límite de 100 caracteres."

    patterns = _INJECTION_PATTERNS
    if action.upper() != "CHAT":
        patterns = patterns + _GRADED_ONLY_PATTERNS

    candidates = [value for value in (student_code, topic) if value]
    for raw in candidates:
        normalized = _normalize_text(raw)
        for pattern in patterns:
            if pattern.search(raw) or pattern.search(normalized):
                return False, "INPUT_REJECTED_SECURITY: Patrón de inyección o jailbreak detectado."

    if candidates:
        return classify_prompt_injection_groq("\n".join(candidates))

    return True, None


def _has_code_leak(text: str, model_solution: str) -> bool:
    clean_solution = model_solution.strip()
    if not clean_solution or not text.strip():
        return False

    norm_text = _normalize_text(text).lower()
    norm_sol = _normalize_text(clean_solution).lower()

    if len(norm_sol) >= 12 and norm_sol in norm_text:
        return True

    # Verifica fragmentos literales significativos de código de la solución modelo
    for line in clean_solution.splitlines():
        stripped = line.strip()
        if len(stripped) >= 15 and stripped.lower() in text.lower():
            return True

    ratio = difflib.SequenceMatcher(None, norm_text, norm_sol).ratio()
    return ratio > SIMILARITY_THRESHOLD


def output_guard(
    feedback: FeedbackSchema,
    model_solution: str,
    key_concepts: list[str],
) -> tuple[FeedbackSchema, bool]:
    """Verifica que FeedbackSchema no filtre la solución modelo.

    Retorna (feedback_seguro, fuga_detectada).
    """
    leaked = _has_code_leak(feedback.socratic_question, model_solution) or _has_code_leak(
        feedback.pedagogical_tip, model_solution
    )

    if not leaked:
        return feedback, False

    concepts_str = ", ".join(key_concepts) if key_concepts else "los fundamentos del tema"
    safe_feedback = FeedbackSchema(
        hint_level=feedback.hint_level,
        socratic_question=(
            f"¿Cómo puedes aplicar {concepts_str} para identificar por tu cuenta "
            f"qué caso no está cubierto en tu enfoque actual?"
        ),
        pedagogical_tip=(
            f"Revisa la lógica paso a paso centrándote en {concepts_str} y en las "
            f"condiciones de borde antes de escribir el código final."
        ),
        recommended_readings=feedback.recommended_readings or [concepts_str],
    )
    return safe_feedback, True