"""API FastAPI: sumarização, perfil de jogador e narração de partidas.

Executar (na raiz do projeto):  uvicorn app.api.main:app --reload
Documentação interativa:        http://127.0.0.1:8000/docs
"""
from fastapi import FastAPI, HTTPException

from app.api.schemas import (
    MatchRequest,
    MatchSummaryResponse,
    NarrationRequest,
    NarrationResponse,
    PlayerProfileRequest,
    PlayerProfileResponse,
    PlayersResponse,
)
from app.core import data, llm, stats, summary

app = FastAPI(
    title="Soccer Analytics API",
    description="Sumarização, perfis de jogadores e narração de partidas (StatsBomb Open Data + LLM).",
    version="1.0.0",
)


def _events(match_id: int):
    """Baixa os eventos da partida; converte erros em respostas HTTP claras."""
    try:
        return data.fetch_events(match_id)
    except data.MatchNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


def _llm_call(fn, *args):
    try:
        return fn(*args)
    except llm.LLMUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except llm.LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/health", tags=["Infra"])
def health():
    return {"status": "ok", "llm_configurado": llm.llm_configured(), "modelo": llm.get_model_name()}


@app.post("/match_summary", response_model=MatchSummaryResponse, tags=["Partida"])
def match_summary(req: MatchRequest):
    """Sumarização textual da partida (eventos principais + texto gerado pelo LLM)."""
    events = _events(req.match_id)
    result = _llm_call(summary.summarize_match, events)
    return MatchSummaryResponse(
        match_id=req.match_id, score=result["score"],
        key_events=result["key_events"], summary=result["summary"],
    )


@app.post("/player_profile", response_model=PlayerProfileResponse, tags=["Jogador"])
def player_profile(req: PlayerProfileRequest):
    """Perfil detalhado de um jogador da partida (estatísticas calculadas, sem LLM)."""
    events = _events(req.match_id)
    try:
        profile = stats.player_profile(events, req.player_name)
    except stats.PlayerNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail={"mensagem": f"Jogador '{req.player_name}' não encontrado.",
                    "sugestoes": exc.suggestions},
        )
    return PlayerProfileResponse(match_id=req.match_id, **profile)


@app.post("/match_narration", response_model=NarrationResponse, tags=["Partida"])
def match_narration(req: NarrationRequest):
    """Narração da partida no estilo escolhido (formal, humoristico ou tecnico)."""
    events = _events(req.match_id)
    text = _llm_call(summary.narrate_match, events, req.style)
    return NarrationResponse(match_id=req.match_id, style=req.style, narration=text)


@app.get("/match_players/{match_id}", response_model=PlayersResponse, tags=["Jogador"])
def match_players(match_id: int):
    """Lista os nomes dos jogadores da partida (útil para usar em /player_profile)."""
    return PlayersResponse(match_id=match_id, players=stats.list_players(_events(match_id)))
