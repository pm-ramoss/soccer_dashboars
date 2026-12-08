"""Acesso aos dados abertos do StatsBomb (sem dependência de Streamlit/FastAPI)."""
from __future__ import annotations

import warnings
from functools import lru_cache

import pandas as pd
from statsbombpy import sb

# A API aberta do StatsBomb emite um aviso "NoAuthWarning" a cada chamada; é esperado.
warnings.filterwarnings("ignore", message=".*credentials were not supplied.*")


class MatchNotFoundError(Exception):
    """A partida não existe nos dados abertos (ou não pôde ser baixada)."""


def get_raw_match_data(match_id: int) -> dict:
    """Recebe o ID de uma partida e devolve os dados brutos da API do StatsBomb.

    Retorno:
        {"match_id": int, "events": DataFrame com todos os eventos,
         "lineups": {nome_da_equipe: DataFrame com a escalação}}
    """
    try:
        events = sb.events(match_id=match_id)
        lineups = sb.lineups(match_id=match_id)
    except Exception as exc:  # statsbombpy lança erros HTTP/JSON variados
        raise MatchNotFoundError(f"Não foi possível obter a partida {match_id}: {exc}") from exc
    if events is None or len(events) == 0:
        raise MatchNotFoundError(f"A partida {match_id} não possui eventos.")
    return {"match_id": match_id, "events": events, "lineups": lineups}


@lru_cache(maxsize=16)
def fetch_events(match_id: int) -> pd.DataFrame:
    """Eventos de uma partida, com cache em memória (evita baixar de novo a cada requisição)."""
    return get_raw_match_data(match_id)["events"]


def load_competitions() -> pd.DataFrame:
    """Todas as competições/temporadas disponíveis nos dados abertos."""
    return sb.competitions()


def load_matches(competition_id: int, season_id: int) -> pd.DataFrame:
    """Partidas de uma competição/temporada, com uma coluna `label` amigável."""
    matches = sb.matches(competition_id=competition_id, season_id=season_id).copy()
    matches["label"] = (
        matches["home_team"]
        + " "
        + matches["home_score"].astype(str)
        + " x "
        + matches["away_score"].astype(str)
        + " "
        + matches["away_team"]
        + "  ("
        + matches["match_date"].astype(str)
        + ")"
    )
    return matches.sort_values("match_date", ascending=False)
