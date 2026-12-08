"""Cliente de LLM (Groq). Lê GROQ_API_KEY do ambiente ou do arquivo .env."""
from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODEL = "llama-3.3-70b-versatile"


class LLMUnavailableError(Exception):
    """GROQ_API_KEY não configurada."""


class LLMError(Exception):
    """Falha ao chamar o provedor de LLM."""


def get_model_name() -> str:
    return os.getenv("GROQ_MODEL", DEFAULT_MODEL)


def llm_configured() -> bool:
    return bool(os.getenv("GROQ_API_KEY"))


def generate(system: str, user: str, temperature: float = 0.4, max_tokens: int = 800) -> str:
    """Envia um prompt (system + user) ao Groq e devolve o texto gerado."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise LLMUnavailableError(
            "GROQ_API_KEY não configurada. Copie .env.example para .env e preencha a chave."
        )
    try:
        from groq import Groq

        client = Groq(api_key=api_key)
        resp = client.chat.completions.create(
            model=get_model_name(),
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception as exc:
        raise LLMError(f"Erro ao chamar o Groq: {exc}") from exc
