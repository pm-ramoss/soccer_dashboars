"""Agente ReAct (LangChain + LangGraph + Groq) que responde perguntas sobre a partida."""
from __future__ import annotations

import os

import pandas as pd
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.prebuilt import create_react_agent

from app.core import agent_tools as T
from app.core import llm, prompts


def build_agent(events: pd.DataFrame):
    """Cria um agente ReAct com as ferramentas ligadas aos eventos da partida escolhida."""

    @tool
    def ranking_jogadores(metrica: str, periodo: str = "todos", equipe: str = "", top: int = 5) -> str:
        """Ranking de jogadores por uma métrica.
        metrica: passes, passes_certos, precisao_passe, finalizacoes, finalizacoes_no_alvo, gols,
        assistencias, xg, desarmes, interceptacoes, faltas, amarelos, vermelhos, minutos.
        periodo: 'todos', '1T' (primeiro tempo) ou '2T' (segundo tempo).
        equipe: nome da equipe (opcional). top: quantos jogadores mostrar."""
        return T.ranking_jogadores(events, metrica, periodo, equipe, top)

    @tool
    def consultar_eventos(tipo: str, jogador: str = "", equipe: str = "",
                          periodo: str = "todos", limite: int = 15) -> str:
        """Consulta eventos da partida. tipo: gols, chutes, passes, faltas, cartoes, desarmes,
        interceptacoes ou substituicoes. Filtros opcionais: jogador, equipe,
        periodo ('todos', '1T', '2T') e limite de linhas."""
        return T.consultar_eventos(events, tipo, jogador, equipe, periodo, limite)

    @tool
    def perfil_jogador(jogador: str) -> str:
        """Estatísticas completas de um jogador (aceita nome parcial)."""
        return T.perfil_jogador(events, jogador)

    @tool
    def comparar_jogadores(jogador_a: str, jogador_b: str) -> str:
        """Compara lado a lado as estatísticas de dois jogadores da partida."""
        return T.comparar_jogadores(events, jogador_a, jogador_b)

    @tool
    def eventos_principais() -> str:
        """Placar e eventos principais (gols, assistências, cartões, substituições)."""
        return T.eventos_principais(events)

    model = ChatGroq(model=llm.get_model_name(), temperature=0, api_key=os.getenv("GROQ_API_KEY"))
    tools = [ranking_jogadores, consultar_eventos, perfil_jogador, comparar_jogadores, eventos_principais]
    return create_react_agent(model, tools, prompt=prompts.AGENT_SYSTEM)


def ask_agent(agent, question: str, history: list[tuple[str, str]] | None = None) -> tuple[str, list[str]]:
    """Faz uma pergunta ao agente. Retorna (resposta, passos) — passos = ferramentas chamadas."""
    messages = list(history or []) + [("user", question)]
    result = agent.invoke({"messages": messages})
    steps: list[str] = []
    for msg in result["messages"]:
        for call in getattr(msg, "tool_calls", None) or []:
            steps.append(f"🔧 {call['name']}({call['args']})")
    answer = result["messages"][-1].content
    return answer, steps
