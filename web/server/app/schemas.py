from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

ID = r"^[A-Za-z0-9._:-]+$"
TEXT = r"^[^\x00-\x1f\x7f]+$"


class LoginIn(BaseModel):
    login: str = Field(min_length=1, max_length=64, pattern=TEXT)
    password: str = Field(min_length=1, max_length=128, pattern=TEXT)


class RegistrationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tournament_id: str = Field(min_length=1, max_length=64, pattern=ID)
    nickname: str = Field(min_length=3, max_length=48, pattern=TEXT)
    team_members: list[Annotated[str, Field(min_length=3, max_length=32, pattern=TEXT)]] | None = Field(
        default=None, min_length=2, max_length=5)


class RegistrationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nickname: str = Field(min_length=3, max_length=48, pattern=TEXT)


class MatchResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    winner_reg_id: str = Field(min_length=1, max_length=64, pattern=ID)
