import pytest

from app.core import stats
from tests.conftest import AWAY, HOME


def test_score_includes_own_goal(events):
    s = stats.match_score(events)
    assert (s["home_team"], s["away_team"]) == (HOME, AWAY)
    assert s["home_score"] == 2  # gol de Caio + gol contra de Gui
    assert s["away_score"] == 1  # pênalti de Eva


def test_key_events_goal_assist_card_sub(events):
    ke = stats.key_events(events)
    kinds = [e["kind"] for e in ke]
    assert kinds.count("gol") == 2 and "gol_contra" in kinds
    assert "cartao_amarelo" in kinds and "cartao_vermelho" in kinds and "substituicao" in kinds
    caio = next(e for e in ke if e["player"] == "Caio")
    assert caio["assist"] == "Bia"
    eva = next(e for e in ke if e["player"] == "Eva" and e["kind"] == "gol")
    assert eva["detail"] == "pênalti"
    assert [e["minute"] for e in ke] == sorted(e["minute"] for e in ke)


def test_minutes_played(events):
    m = stats.minutes_played(events)
    assert m["Ana"] == 90
    assert m["Davi"] == 60 and m["Ivo"] == 30  # substituição aos 60
    assert m["Hugo"] == 75  # expulso aos 75


def test_profile_ana(events):
    p = stats.player_profile(events, "ana")
    assert p["jogador"] == "Ana" and p["equipe"] == HOME
    assert p["passes"] == 3 and p["passes_certos"] == 2
    assert p["precisao_passe"] == pytest.approx(66.7)
    assert p["finalizacoes"] == 1 and p["finalizacoes_no_alvo"] == 1
    assert p["minutos"] == 90


def test_profile_assist_goal_tackle_cards(events):
    assert stats.player_profile(events, "Bia")["assistencias"] == 1
    assert stats.player_profile(events, "Caio")["gols"] == 1
    fabio = stats.player_profile(events, "Fabio")
    assert fabio["desarmes"] == 1 and fabio["amarelos"] == 1 and fabio["faltas"] == 1
    assert stats.player_profile(events, "Hugo")["vermelhos"] == 1


def test_ranking_by_period(events):
    top_passes = stats.ranking(events, "passes", top=1)
    assert top_passes.iloc[0]["jogador"] == "Bia" or top_passes.iloc[0]["jogador"] == "Ana"
    shots_2t = stats.ranking(events, "finalizacoes", periodo="2T", top=5)
    assert set(shots_2t[shots_2t["finalizacoes"] > 0]["jogador"]) == {"Eva", "Hugo"}
    shots_1t = stats.ranking(events, "finalizacoes", periodo="1T", top=5)
    assert set(shots_1t[shots_1t["finalizacoes"] > 0]["jogador"]) == {"Caio", "Ana"}


def test_resolve_player_partial_accent_and_missing(events):
    assert stats.resolve_player(events, "  CAIO ") == "Caio"
    with pytest.raises(stats.PlayerNotFoundError) as exc:
        stats.resolve_player(events, "Zzz")
    assert isinstance(exc.value.suggestions, list)


def test_compare_players(events):
    df = stats.compare_players(events, "Ana", "Eva")
    assert list(df.columns) == ["metrica", "Ana", "Eva"]
    assert df[df["metrica"] == "passes"].iloc[0]["Ana"] == 3


def test_query_events_goals_and_cards(events):
    goals = stats.query_events(events, "gols")
    assert len(goals) == 2
    cards = stats.query_events(events, "cartoes")
    assert len(cards) == 2
    assert len(stats.query_events(events, "passes", jogador="Ana")) == 3
    assert len(stats.query_events(events, "desarmes", equipe="time fora")) == 1


def test_basic_match_stats(events):
    b = stats.basic_match_stats(events)
    assert b["total_goals"] == 2 and b["total_shots"] == 4
