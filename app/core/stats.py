"""Estatísticas, eventos principais e perfis de jogadores a partir dos eventos do StatsBomb.

Todas as funções recebem o DataFrame de eventos (`statsbombpy.sb.events`) e não
dependem de Streamlit, FastAPI ou LLM, então são fáceis de testar.
"""
from __future__ import annotations

import difflib
import unicodedata

import pandas as pd

PERIODOS = {"todos": None, "1T": 1, "2T": 2}
SHOT_ON_TARGET = {"Goal", "Saved", "Saved to Post"}


class PlayerNotFoundError(Exception):
    def __init__(self, query: str, suggestions: list[str]):
        self.query = query
        self.suggestions = suggestions
        super().__init__(f"Jogador '{query}' não encontrado. Sugestões: {suggestions}")


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _col(df: pd.DataFrame, name: str) -> pd.Series:
    """Coluna do DataFrame ou série vazia (NaN) se a coluna não existir nessa partida."""
    if name in df.columns:
        return df[name]
    return pd.Series([None] * len(df), index=df.index, dtype="object")


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in text if not unicodedata.combining(c)).lower().strip()


def _of_type(events: pd.DataFrame, type_name: str) -> pd.DataFrame:
    return events[events["type"] == type_name]


def filter_period(events: pd.DataFrame, periodo: str | int | None = "todos") -> pd.DataFrame:
    """Filtra por período: 'todos', '1T', '2T' (ou 1/2). Prorrogação/pênaltis só em 'todos'."""
    if periodo is None:
        return events
    if isinstance(periodo, str):
        periodo = PERIODOS.get(periodo, None)
    if periodo is None:
        return events
    return events[events["period"] == periodo]


def list_players(events: pd.DataFrame) -> list[str]:
    return sorted(events["player"].dropna().unique().tolist())


def resolve_player(events: pd.DataFrame, query: str) -> str:
    """Encontra o nome exato do jogador a partir de um texto parcial (sem acento/maiúscula)."""
    players = list_players(events)
    q = _norm(query)
    for p in players:
        if _norm(p) == q:
            return p
    tokens = q.split()
    matches = [p for p in players if all(t in _norm(p) for t in tokens)]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise PlayerNotFoundError(query, matches[:5])
    close = difflib.get_close_matches(q, [_norm(p) for p in players], n=5, cutoff=0.5)
    suggestions = [p for p in players if _norm(p) in close]
    raise PlayerNotFoundError(query, suggestions)


# --------------------------------------------------------------------------- #
# Estatísticas gerais da partida
# --------------------------------------------------------------------------- #
def basic_match_stats(events: pd.DataFrame) -> dict:
    """Gols, chutes, passes, precisão de passe e conversão (mesma lógica do protótipo)."""
    shots = _of_type(events, "Shot")
    passes = _of_type(events, "Pass")
    goals = shots[shots["shot_outcome"] == "Goal"]
    successful = passes[passes["pass_outcome"].isna()]
    return {
        "total_goals": len(goals),
        "total_shots": len(shots),
        "total_passes": len(passes),
        "successful_passes": len(successful),
        "pass_accuracy": (len(successful) / len(passes) * 100) if len(passes) else 0.0,
        "conversion_rate": (len(goals) / len(shots) * 100) if len(shots) else 0.0,
    }


def match_teams(events: pd.DataFrame) -> tuple[str, str]:
    """(mandante, visitante). O 1º evento 'Starting XI' é do mandante no StatsBomb."""
    xi = _of_type(events, "Starting XI")
    if len(xi) >= 2:
        return xi.iloc[0]["team"], xi.iloc[1]["team"]
    teams = events["team"].dropna().unique().tolist()
    return teams[0], teams[1] if len(teams) > 1 else teams[0]


def match_score(events: pd.DataFrame) -> dict:
    """Placar no tempo regulamentar + prorrogação (inclui gols contra), e pênaltis se houver."""
    home, away = match_teams(events)
    score = {home: 0, away: 0}
    shots = _of_type(events, "Shot")
    goals = shots[(shots["shot_outcome"] == "Goal") & (shots["period"] <= 4)]
    for team in goals["team"]:
        score[team] = score.get(team, 0) + 1
    og = _of_type(events, "Own Goal For")  # time beneficiado
    for team in og["team"]:
        score[team] = score.get(team, 0) + 1
    pens = shots[(shots["shot_outcome"] == "Goal") & (shots["period"] == 5)]
    shootout = {home: 0, away: 0}
    for team in pens["team"]:
        shootout[team] = shootout.get(team, 0) + 1
    return {
        "home_team": home,
        "away_team": away,
        "home_score": score[home],
        "away_score": score[away],
        "shootout": shootout if len(pens) else None,
    }


# --------------------------------------------------------------------------- #
# Eventos principais (gols, assistências, cartões, substituições)
# --------------------------------------------------------------------------- #
def _cards(events: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for col in ("foul_committed_card", "bad_behaviour_card"):
        card = _col(events, col)
        sub = events[card.notna()].copy()
        if len(sub):
            sub["card"] = card[card.notna()]
            parts.append(sub)
    if not parts:
        return events.iloc[0:0].assign(card=pd.Series(dtype="object"))
    return pd.concat(parts)


def key_events(events: pd.DataFrame) -> list[dict]:
    """Lista cronológica de eventos principais.

    Cada item: {minute, period, kind, team, player, assist, detail}
    kind ∈ gol | gol_contra | cartao_amarelo | cartao_vermelho | substituicao
    """
    out: list[dict] = []
    by_id = events.set_index("id") if "id" in events.columns else None

    shots = _of_type(events, "Shot")
    for _, r in shots[(shots["shot_outcome"] == "Goal") & (shots["period"] <= 4)].iterrows():
        assist = None
        key_pass = r.get("shot_key_pass_id")
        if by_id is not None and isinstance(key_pass, str) and key_pass in by_id.index:
            assist = by_id.loc[key_pass].get("player")
        if assist is None:  # fallback: passe marcado como assistência para esse chute
            ps = _of_type(events, "Pass")
            hit = ps[_col(ps, "pass_assisted_shot_id") == r.get("id")]
            if len(hit):
                assist = hit.iloc[0]["player"]
        penalty = r.get("shot_type") == "Penalty"
        out.append({
            "minute": int(r["minute"]), "period": int(r["period"]), "kind": "gol",
            "team": r["team"], "player": r["player"], "assist": assist,
            "detail": "pênalti" if penalty else "",
        })

    for _, r in _of_type(events, "Own Goal Against").iterrows():
        out.append({
            "minute": int(r["minute"]), "period": int(r["period"]), "kind": "gol_contra",
            "team": r["team"], "player": r["player"], "assist": None, "detail": "gol contra",
        })

    for _, r in _cards(events).iterrows():
        card = r["card"]
        kind = "cartao_amarelo" if card == "Yellow Card" else "cartao_vermelho"
        detail = "segundo amarelo" if card == "Second Yellow" else ""
        out.append({
            "minute": int(r["minute"]), "period": int(r["period"]), "kind": kind,
            "team": r["team"], "player": r["player"], "assist": None, "detail": detail,
        })

    for _, r in _of_type(events, "Substitution").iterrows():
        out.append({
            "minute": int(r["minute"]), "period": int(r["period"]), "kind": "substituicao",
            "team": r["team"], "player": r["player"],
            "assist": None, "detail": f"entra {r.get('substitution_replacement')}",
        })

    return sorted(out, key=lambda e: (e["period"], e["minute"]))


def key_events_text(events: pd.DataFrame, kinds: set[str] | None = None) -> str:
    """Versão em texto simples dos eventos principais (usada nos prompts e no agente)."""
    labels = {
        "gol": "Gol", "gol_contra": "Gol contra", "cartao_amarelo": "Cartão amarelo",
        "cartao_vermelho": "Cartão vermelho", "substituicao": "Substituição",
    }
    lines = []
    for e in key_events(events):
        if kinds and e["kind"] not in kinds:
            continue
        txt = f"{e['minute']}' {labels[e['kind']]} — {e['player']} ({e['team']})"
        if e["assist"]:
            txt += f", assistência de {e['assist']}"
        if e["detail"]:
            txt += f" [{e['detail']}]"
        lines.append(txt)
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Minutos jogados e estatísticas por jogador
# --------------------------------------------------------------------------- #
def minutes_played(events: pd.DataFrame) -> dict[str, int]:
    """Minutos de cada jogador: titulares de 0 até o fim, com substituições e expulsões."""
    regular = events[events["period"] <= 4]
    end = int(regular["minute"].max()) if len(regular) else 90
    start: dict[str, int] = {}
    stop: dict[str, int] = {}

    for _, r in _of_type(events, "Starting XI").iterrows():
        tactics = r.get("tactics")
        if isinstance(tactics, dict):
            for item in tactics.get("lineup", []):
                start[item["player"]["name"]] = 0

    for _, r in _of_type(events, "Substitution").iterrows():
        stop[r["player"]] = int(r["minute"])
        replacement = r.get("substitution_replacement")
        if isinstance(replacement, str):
            start[replacement] = int(r["minute"])

    cards = _cards(events)
    for _, r in cards[cards["card"].isin(["Red Card", "Second Yellow"])].iterrows():
        stop[r["player"]] = min(stop.get(r["player"], end), int(r["minute"]))

    return {p: max(stop.get(p, end) - s, 0) for p, s in start.items()}


def player_stats_table(events: pd.DataFrame, periodo: str | None = "todos") -> pd.DataFrame:
    """Tabela com uma linha por jogador (estatísticas do período pedido).

    Colunas: jogador, equipe, minutos, passes, passes_certos, precisao_passe, finalizacoes,
    finalizacoes_no_alvo, gols, assistencias, xg, desarmes, interceptacoes, faltas,
    amarelos, vermelhos.
    """
    mins = minutes_played(events)  # minutos sempre da partida inteira
    ev = filter_period(events, periodo)
    players = ev[["player", "team"]].dropna().drop_duplicates("player")
    # garante jogadores que só aparecem em eventos de outro período
    base = pd.DataFrame({"jogador": players["player"].values, "equipe": players["team"].values})

    def count(sub: pd.DataFrame, col: str = "player") -> pd.Series:
        return sub.groupby(col).size()

    passes = _of_type(ev, "Pass")
    ok = passes[passes["pass_outcome"].isna()]
    shots = _of_type(ev, "Shot")
    on_target = shots[shots["shot_outcome"].isin(SHOT_ON_TARGET)]
    goals = shots[shots["shot_outcome"] == "Goal"]
    assists = passes[_col(passes, "pass_goal_assist").eq(True)]
    duels = _of_type(ev, "Duel")
    tackles = duels[_col(duels, "duel_type") == "Tackle"]
    cards = _cards(ev)
    yellow = cards[cards["card"] == "Yellow Card"]
    red = cards[cards["card"].isin(["Red Card", "Second Yellow"])]

    series = {
        "passes": count(passes), "passes_certos": count(ok),
        "finalizacoes": count(shots), "finalizacoes_no_alvo": count(on_target),
        "gols": count(goals), "assistencias": count(assists),
        "desarmes": count(tackles), "interceptacoes": count(_of_type(ev, "Interception")),
        "faltas": count(_of_type(ev, "Foul Committed")),
        "amarelos": count(yellow), "vermelhos": count(red),
    }
    xg = shots.groupby("player")["shot_statsbomb_xg"].sum() if "shot_statsbomb_xg" in shots else None

    df = base.set_index("jogador")
    df["minutos"] = pd.Series(mins).reindex(df.index).fillna(0).astype(int)
    for name, s in series.items():
        df[name] = s.reindex(df.index).fillna(0).astype(int)
    df["xg"] = (xg.reindex(df.index).fillna(0.0) if xg is not None else 0.0)
    df["xg"] = df["xg"].astype(float).round(2)
    df["precisao_passe"] = (
        (df["passes_certos"] / df["passes"].where(df["passes"] > 0) * 100).fillna(0.0).round(1)
    )
    cols = ["equipe", "minutos", "passes", "passes_certos", "precisao_passe", "finalizacoes",
            "finalizacoes_no_alvo", "gols", "assistencias", "xg", "desarmes",
            "interceptacoes", "faltas", "amarelos", "vermelhos"]
    return df[cols].reset_index()


def player_profile(events: pd.DataFrame, player_query: str) -> dict:
    """Perfil de um jogador (aceita nome parcial). Levanta PlayerNotFoundError se não achar."""
    name = resolve_player(events, player_query)
    table = player_stats_table(events)
    row = table[table["jogador"] == name].iloc[0].to_dict()
    row = {k: (v.item() if hasattr(v, "item") else v) for k, v in row.items()}
    return row


def compare_players(events: pd.DataFrame, a: str, b: str) -> pd.DataFrame:
    """Tabela lado a lado (métrica x jogador A x jogador B)."""
    pa, pb = player_profile(events, a), player_profile(events, b)
    metrics = ["equipe", "minutos", "passes", "passes_certos", "precisao_passe", "finalizacoes",
               "finalizacoes_no_alvo", "gols", "assistencias", "xg", "desarmes",
               "interceptacoes", "faltas", "amarelos", "vermelhos"]
    name_a, name_b = pa["jogador"], pb["jogador"]
    if name_a == name_b:
        name_b += " (B)"
    return pd.DataFrame({"metrica": metrics,
                         name_a: [pa[m] for m in metrics],
                         name_b: [pb[m] for m in metrics]})


def ranking(events: pd.DataFrame, metrica: str, periodo: str = "todos",
            equipe: str | None = None, top: int = 5) -> pd.DataFrame:
    """Top jogadores por métrica (ex.: passes, finalizacoes, gols), com filtro de período/equipe."""
    table = player_stats_table(events, periodo)
    if metrica not in table.columns or metrica in ("jogador", "equipe"):
        raise ValueError(f"Métrica inválida: {metrica}. Use uma de: {list(table.columns[2:])}")
    if equipe:
        table = table[table["equipe"].map(_norm) == _norm(equipe)]
    return table.sort_values(metrica, ascending=False).head(top)[["jogador", "equipe", metrica]]


# --------------------------------------------------------------------------- #
# Consulta genérica de eventos
# --------------------------------------------------------------------------- #
EVENT_TYPE_ALIASES = {
    "gol": ("Shot", "Goal"), "gols": ("Shot", "Goal"),
    "chute": ("Shot", None), "chutes": ("Shot", None), "finalizacao": ("Shot", None),
    "finalizacoes": ("Shot", None), "passe": ("Pass", None), "passes": ("Pass", None),
    "falta": ("Foul Committed", None), "faltas": ("Foul Committed", None),
    "interceptacao": ("Interception", None), "interceptacoes": ("Interception", None),
    "substituicao": ("Substitution", None), "substituicoes": ("Substitution", None),
    "desarme": ("Duel", "Tackle"), "desarmes": ("Duel", "Tackle"),
}


def query_events(events: pd.DataFrame, tipo: str, jogador: str | None = None,
                 equipe: str | None = None, periodo: str = "todos", limite: int = 15) -> pd.DataFrame:
    """Consulta eventos por tipo (em português ou nome StatsBomb), jogador, equipe e período."""
    key = _norm(tipo)
    ev = filter_period(events, periodo)
    if key in ("cartao", "cartoes"):
        ev = _cards(ev)
    elif key in EVENT_TYPE_ALIASES:
        type_name, detail = EVENT_TYPE_ALIASES[key]
        ev = _of_type(ev, type_name)
        if detail == "Goal":
            ev = ev[ev["shot_outcome"] == "Goal"]
        elif detail == "Tackle":
            ev = ev[_col(ev, "duel_type") == "Tackle"]
    else:
        ev = _of_type(ev, tipo)
    if jogador:
        ev = ev[ev["player"] == resolve_player(events, jogador)]
    if equipe:
        ev = ev[ev["team"].map(_norm) == _norm(equipe)]
    cols = [c for c in ["minute", "second", "team", "player", "type", "card",
                        "pass_outcome", "shot_outcome"] if c in ev.columns]
    return ev.sort_values(["period", "minute", "second"])[cols].head(limite)
