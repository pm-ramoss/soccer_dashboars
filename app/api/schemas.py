"""Modelos Pydantic (validação de entrada e saída) da API."""
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

NarrationStyle = Literal["formal", "humoristico", "tecnico"]


class MatchRequest(BaseModel):
    match_id: int = Field(..., gt=0, description="ID da partida no StatsBomb Open Data", examples=[3869685])


class PlayerProfileRequest(MatchRequest):
    player_name: str = Field(..., min_length=2, description="Nome (ou parte do nome) do jogador",
                             examples=["Messi"])


class NarrationRequest(MatchRequest):
    style: NarrationStyle = Field(..., description="Estilo da narração")


class Score(BaseModel):
    home_team: str
    away_team: str
    home_score: int
    away_score: int
    shootout: Optional[dict[str, int]] = None


class KeyEvent(BaseModel):
    minute: int
    period: int
    kind: Literal["gol", "gol_contra", "cartao_amarelo", "cartao_vermelho", "substituicao"]
    team: str
    player: str
    assist: Optional[str] = None
    detail: str = ""


class MatchSummaryResponse(BaseModel):
    match_id: int
    score: Score
    key_events: list[KeyEvent]
    summary: str


class PlayerProfileResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    match_id: int
    jogador: str
    equipe: str
    minutos: int
    passes: int
    passes_certos: int
    precisao_passe: float
    finalizacoes: int
    finalizacoes_no_alvo: int
    gols: int
    assistencias: int
    xg: float
    desarmes: int
    interceptacoes: int
    faltas: int
    amarelos: int
    vermelhos: int


class NarrationResponse(BaseModel):
    match_id: int
    style: NarrationStyle
    narration: str


class PlayersResponse(BaseModel):
    match_id: int
    players: list[str]
