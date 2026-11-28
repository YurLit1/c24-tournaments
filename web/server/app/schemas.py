from pydantic import BaseModel, ConfigDict, Field


class LoginIn(BaseModel):
    login: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class RegistrationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tournament_id: str = Field(min_length=1, max_length=64)
    nickname: str = Field(min_length=3, max_length=32)


class RegistrationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nickname: str = Field(min_length=3, max_length=32)


class MatchResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    winner_reg_id: str = Field(min_length=1, max_length=64)
