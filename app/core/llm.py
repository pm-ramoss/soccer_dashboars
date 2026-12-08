"""Cliente de LLM (Groq). Lê GROQ_API_KEY do ambiente ou do arquivo .env."""
from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODEL = "llama-3.3-70b-versatile"
# Ordem de preferência quando GROQ_MODEL não existe/não está disponível para a sua chave.
PREFERRED_MODELS = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "llama-3.1-8b-instant",
]
_NOT_CHAT = ("whisper", "orpheus", "guard", "tts", "embed")
_resolved: dict[str, str] = {}


class LLMUnavailableError(Exception):
    """GROQ_API_KEY não configurada."""


class LLMError(Exception):
    """Falha ao chamar o provedor de LLM."""


def list_available_models() -> list[str]:
    """IDs de modelos de chat que a SUA chave consegue usar."""
    from groq import Groq

    ids = [m.id for m in Groq(api_key=os.getenv("GROQ_API_KEY")).models.list().data]
    return sorted(i for i in ids if not any(t in i.lower() for t in _NOT_CHAT))


def pick_model(available: list[str], wanted: str | None = None) -> str | None:
    """Escolhe o modelo: o pedido (se disponível), senão o primeiro preferido disponível."""
    if wanted and wanted in available:
        return wanted
    for m in PREFERRED_MODELS:
        if m in available:
            return m
    return available[0] if available else None


def get_model_name() -> str:
    """Modelo em uso. Com chave configurada, valida contra a lista da conta (1 vez por execução)."""
    wanted = os.getenv("GROQ_MODEL") or DEFAULT_MODEL
    if not os.getenv("GROQ_API_KEY"):
        return wanted
    if wanted not in _resolved:
        try:
            _resolved[wanted] = pick_model(list_available_models(), wanted) or wanted
        except Exception:  # sem rede ou erro ao listar: usa o pedido e deixa a chamada falhar com clareza
            return wanted
    return _resolved[wanted]


def llm_configured() -> bool:
    return bool(os.getenv("GROQ_API_KEY"))


def generate(system: str, user: str, temperature: float = 0.4, max_tokens: int = 800) -> str:
    """Envia um prompt (system + user) ao Groq e devolve o texto gerado."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise LLMUnavailableError(
            "GROQ_API_KEY não configurada. Copie .env.example para .env e preencha a chave."
        )
    model = get_model_name()
    extra = {}
    if "gpt-oss" in model:
        # modelos de raciocínio gastam tokens "pensando": reduz o esforço e aumenta o limite
        extra = {"extra_body": {"reasoning_effort": "low"}}
        max_tokens = max(max_tokens, 2000)
    try:
        from groq import Groq

        resp = Groq(api_key=api_key).chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=temperature,
            max_tokens=max_tokens,
            **extra,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception as exc:
        raise LLMError(f"Erro ao chamar o Groq (modelo '{model}'): {exc}") from exc
