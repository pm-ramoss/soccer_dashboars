"""Funções que o agente ReAct usa como ferramentas.

Cada função recebe os eventos da partida e devolve TEXTO (o que o LLM lê).
Ficam no núcleo, sem LangChain, para poderem ser testadas sem LLM nem internet.
O arquivo app/streamlit_app/agent.py apenas "embrulha" estas funções como tools.
"""
from __future__ import annotations

import pandas as pd

from app.core import stats

METRICAS = ["passes", "passes_certos", "precisao_passe", "finalizacoes", "finalizacoes_no_alvo",
            "gols", "assistencias", "xg", "desarmes", "interceptacoes", "faltas",
            "amarelos", "vermelhos", "minutos"]


def _df_text(df: pd.DataFrame) -> str:
    return "Nenhum resultado." if df.empty else df.to_string(index=False)


def ranking_jogadores(events: pd.DataFrame, metrica: str, periodo: str = "todos",
                      equipe: str = "", top: int = 5) -> str:
    try:
        df = stats.ranking(events, metrica, periodo=periodo, equipe=equipe or None, top=top)
    except ValueError as exc:
        return f"Erro: {exc}. Métricas válidas: {METRICAS}"
    return _df_text(df)


def consultar_eventos(events: pd.DataFrame, tipo: str, jogador: str = "", equipe: str = "",
                      periodo: str = "todos", limite: int = 15) -> str:
    try:
        df = stats.query_events(events, tipo, jogador or None, equipe or None, periodo, limite)
    except stats.PlayerNotFoundError as exc:
        return f"Jogador não encontrado. Sugestões: {exc.suggestions}"
    return _df_text(df)


def perfil_jogador(events: pd.DataFrame, jogador: str) -> str:
    try:
        p = stats.player_profile(events, jogador)
    except stats.PlayerNotFoundError as exc:
        return f"Jogador não encontrado. Sugestões: {exc.suggestions}"
    return "\n".join(f"{k}: {v}" for k, v in p.items())


def comparar_jogadores(events: pd.DataFrame, jogador_a: str, jogador_b: str) -> str:
    try:
        return _df_text(stats.compare_players(events, jogador_a, jogador_b))
    except stats.PlayerNotFoundError as exc:
        return f"Jogador não encontrado ('{exc.query}'). Sugestões: {exc.suggestions}"


def eventos_principais(events: pd.DataFrame) -> str:
    sc = stats.match_score(events)
    head = f"{sc['home_team']} {sc['home_score']} x {sc['away_score']} {sc['away_team']}"
    return head + "\n" + (stats.key_events_text(events) or "Sem eventos principais.")
