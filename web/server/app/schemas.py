from pydantic import BaseModel, ConfigDict, Field


class LoginIn(BaseModel):
    login: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class RegistrationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tournament_id: str = Field(min_length=1, max_length=64)
    nickname: str = Field(min_length=3, max_length=32)
