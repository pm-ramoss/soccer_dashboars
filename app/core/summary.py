"""Sumarização e narração de partidas com LLM, a partir dos eventos principais."""
from __future__ import annotations

import pandas as pd

from app.core import llm, prompts, stats

STYLES = tuple(prompts.NARRATION_STYLES.keys())


def _team_stats_lines(events: pd.DataFrame) -> list[str]:
    table = stats.player_stats_table(events)
    lines = []
    for team, g in table.groupby("equipe"):
        passes, ok = int(g["passes"].sum()), int(g["passes_certos"].sum())
        acc = (ok / passes * 100) if passes else 0.0
        lines.append(
            f"{team}: {int(g['finalizacoes'].sum())} finalizações "
            f"({int(g['finalizacoes_no_alvo'].sum())} no alvo), xG {g['xg'].sum():.2f}, "
            f"{passes} passes ({acc:.0f}% de acerto), {int(g['desarmes'].sum())} desarmes"
        )
    return lines


def build_facts(events: pd.DataFrame) -> str:
    """Texto com os fatos da partida (é o único contexto que o LLM recebe)."""
    sc = stats.match_score(events)
    lines = [f"Partida: {sc['home_team']} {sc['home_score']} x {sc['away_score']} {sc['away_team']}"]
    if sc["shootout"]:
        so = sc["shootout"]
        lines.append(f"Decisão por pênaltis: {sc['home_team']} {so[sc['home_team']]} x "
                     f"{so[sc['away_team']]} {sc['away_team']}")
    lines.append("\nEventos principais:")
    lines.append(stats.key_events_text(events) or "(nenhum evento principal)")
    lines.append("\nEstatísticas por equipe:")
    lines.extend(_team_stats_lines(events))
    return "\n".join(lines)


def summarize_match(events: pd.DataFrame) -> dict:
    """Retorna {score, key_events, facts, summary}. O `summary` é gerado pelo LLM."""
    facts = build_facts(events)
    text = llm.generate(prompts.SYSTEM_BASE, f"{prompts.SUMMARY_INSTRUCTIONS}\n\nFATOS:\n{facts}")
    return {
        "score": stats.match_score(events),
        "key_events": stats.key_events(events),
        "facts": facts,
        "summary": text,
    }


def narrate_match(events: pd.DataFrame, style: str) -> str:
    """Narração da partida no estilo escolhido: formal, humoristico ou tecnico."""
    if style not in prompts.NARRATION_STYLES:
        raise ValueError(f"Estilo inválido: {style}. Use um de: {list(STYLES)}")
    user = (
        f"{prompts.NARRATION_STYLES[style]}\n{prompts.NARRATION_INSTRUCTIONS}\n\n"
        f"FATOS:\n{build_facts(events)}"
    )
    return llm.generate(prompts.SYSTEM_BASE, user, temperature=0.8 if style == "humoristico" else 0.5,
                        max_tokens=1000)
