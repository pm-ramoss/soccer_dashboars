from app.core import agent_tools as T


def test_ranking_first_half_shots(events):
    out = T.ranking_jogadores(events, "finalizacoes", "1T", top=2)
    assert "Caio" in out or "Ana" in out


def test_ranking_invalid_metric(events):
    assert "Métricas válidas" in T.ranking_jogadores(events, "banana")


def test_who_passed_most(events):
    out = T.ranking_jogadores(events, "passes", top=1)
    assert "passes" in out and ("Ana" in out or "Bia" in out)


def test_player_not_found_gives_suggestions(events):
    assert "Sugestões" in T.perfil_jogador(events, "Zzzz")
    assert "Sugestões" in T.comparar_jogadores(events, "Ana", "Zzzz")


def test_events_and_compare(events):
    assert "Caio" in T.consultar_eventos(events, "gols")
    assert "Ana" in T.comparar_jogadores(events, "Ana", "Eva")
    assert "Time Casa 2 x 1 Time Fora" in T.eventos_principais(events)
