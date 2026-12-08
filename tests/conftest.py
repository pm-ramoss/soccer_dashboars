"""Partida sintética no formato do StatsBomb, usada nos testes (não precisa de internet)."""
import pandas as pd
import pytest

HOME, AWAY = "Time Casa", "Time Fora"


def _ev(i, type_, team, player, minute, period=1, **extra):
    row = {"id": f"e{i}", "index": i, "type": type_, "team": team, "player": player,
           "minute": minute, "second": 0, "period": period}
    row.update(extra)
    return row


def build_events() -> pd.DataFrame:
    xi = lambda names: {"formation": 442, "lineup": [{"player": {"id": n, "name": n}} for n in names]}
    home_xi = ["Ana", "Bia", "Caio", "Davi"]
    away_xi = ["Eva", "Fabio", "Gui", "Hugo"]
    rows = [
        _ev(1, "Starting XI", HOME, None, 0, tactics=xi(home_xi)),
        _ev(2, "Starting XI", AWAY, None, 0, tactics=xi(away_xi)),
    ]
    n = 3
    # Passes: Ana 3 (1 errado), Bia 2, Eva 1
    for player, team, wrong in [("Ana", HOME, False), ("Ana", HOME, False), ("Ana", HOME, True),
                                ("Bia", HOME, False), ("Bia", HOME, False), ("Eva", AWAY, False)]:
        rows.append(_ev(n, "Pass", team, player, 10 + n, 1 if n < 7 else 2,
                        pass_outcome="Incomplete" if wrong else None))
        n += 1
    # Passe de assistência de Bia para o gol de Caio (chute e100)
    rows.append(_ev(50, "Pass", HOME, "Bia", 20, 1, pass_outcome=None,
                    pass_goal_assist=True, pass_assisted_shot_id="e100"))
    # Gol de Caio (1T, assistência de Bia)
    rows.append(_ev(100, "Shot", HOME, "Caio", 21, 1, shot_outcome="Goal",
                    shot_statsbomb_xg=0.4, shot_key_pass_id="e50", shot_type="Open Play"))
    # Chute defendido de Ana (1T)
    rows.append(_ev(101, "Shot", HOME, "Ana", 30, 1, shot_outcome="Saved", shot_statsbomb_xg=0.1))
    # Gol de pênalti de Eva (2T)
    rows.append(_ev(102, "Shot", AWAY, "Eva", 60, 2, shot_outcome="Goal",
                    shot_statsbomb_xg=0.76, shot_type="Penalty"))
    # Chute para fora de Hugo (2T)
    rows.append(_ev(103, "Shot", AWAY, "Hugo", 70, 2, shot_outcome="Off T", shot_statsbomb_xg=0.05))
    # Gol contra de Gui (favorece HOME)
    rows.append(_ev(104, "Own Goal Against", AWAY, "Gui", 80, 2))
    rows.append(_ev(105, "Own Goal For", HOME, "Ana", 80, 2))
    # Desarmes e falta
    rows.append(_ev(110, "Duel", AWAY, "Fabio", 35, 1, duel_type="Tackle"))
    rows.append(_ev(111, "Duel", AWAY, "Fabio", 36, 1, duel_type="Aerial Lost"))
    rows.append(_ev(112, "Foul Committed", AWAY, "Fabio", 40, 1, foul_committed_card="Yellow Card"))
    # Expulsão de Hugo aos 75
    rows.append(_ev(113, "Foul Committed", AWAY, "Hugo", 75, 2, foul_committed_card="Red Card"))
    # Substituição: Davi sai, Ivo entra aos 60
    rows.append(_ev(114, "Substitution", HOME, "Davi", 60, 2, substitution_replacement="Ivo"))
    rows.append(_ev(115, "Pass", HOME, "Ivo", 65, 2, pass_outcome=None))
    # Fim do jogo
    rows.append(_ev(116, "Half End", HOME, None, 90, 2))
    return pd.DataFrame(rows)


@pytest.fixture
def events() -> pd.DataFrame:
    return build_events()
