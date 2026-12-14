from pydantic import AnyHttpUrl, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class Environment(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )


class DatabaseSettings(Environment):
    database_url: SecretStr

    @field_validator("database_url")
    @classmethod
    def require_postgres(cls, value: SecretStr) -> SecretStr:
        try:
            drivername = make_url(value.get_secret_value()).drivername
        except ArgumentError:
            raise ValueError("use a valid postgresql+psycopg database URL") from None
        if drivername != "postgresql+psycopg":
            raise ValueError("use a postgresql+psycopg database URL")
        return value


class IdentitySettings(DatabaseSettings):
    jwt_secret: SecretStr
    token_ttl_minutes: int = Field(default=1440, ge=1, le=1440)

    @field_validator("jwt_secret")
    @classmethod
    def require_secret_length(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 bytes")
        return value


class ServiceURLs(Environment):
    identity_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:8001")
    catalog_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:8002")


class LearningSettings(DatabaseSettings, ServiceURLs):
    pass


class GatewaySettings(ServiceURLs):
    learning_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:8003")
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
