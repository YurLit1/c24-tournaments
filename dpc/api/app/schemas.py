from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

ID = r"^[A-Za-z0-9._:-]+$"


class MatchResultIn(BaseModel):
    match_id: str = Field(min_length=1, max_length=64, pattern=ID)
    winner_id: str = Field(min_length=1, max_length=64, pattern=ID)
    loser_id: str = Field(min_length=1, max_length=64, pattern=ID)

    @model_validator(mode="after")
    def different_players(self) -> "MatchResultIn":
        if self.winner_id == self.loser_id:
            raise ValueError("winner_id and loser_id must differ")
        return self


class EffectIn(MatchResultIn):
    request_id: UUID
    season: str = Field(min_length=1, max_length=32, pattern=ID)
    executor: str | None = Field(default=None, max_length=128, pattern=r"^[A-Za-z0-9._:@-]+$")


class ComputeIn(BaseModel):
    a: float = 0.0
    b: float = 168.0
    n: int = Field(default=1_000_000, ge=2, le=200_000_000)
    workers: int = Field(default=1, ge=1, le=16)
    method: Literal["midpoint", "trapezoid", "simpson"] = "midpoint"
    order: Literal["forward", "reverse"] = "forward"
    mode: Literal["local", "lock", "none"] = "local"
    pool: Literal["fresh", "warm"] = "fresh"

    @model_validator(mode="after")
    def check(self) -> "ComputeIn":
        if self.b <= self.a:
            raise ValueError("b must be greater than a")
        if self.method == "simpson" and self.n % 2:
            raise ValueError("simpson needs an even n")
        return self


class GenerationIn(BaseModel):
    owner: str = Field(min_length=1, max_length=64, pattern=ID)
    generation: int = Field(ge=1)


class AssignmentIn(GenerationIn):
    player_id: str = Field(min_length=1, max_length=64, pattern=ID)
    match_id: str = Field(min_length=1, max_length=64, pattern=ID)
