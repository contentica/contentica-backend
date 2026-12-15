from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


class Environment(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )


class DatabaseSettings(Environment):
    database_url: SecretStr | None = None
    database_host: str = "127.0.0.1"
    database_port: int = Field(default=5432, ge=1, le=65535)
    database_name: str | None = None
    database_user: str | None = None
    database_password: SecretStr | None = None

    def sqlalchemy_url(self) -> URL:
        if self.database_url is not None:
            try:
                url = make_url(self.database_url.get_secret_value())
            except (ArgumentError, ValueError):
                raise ValueError("use a valid postgresql+psycopg database URL") from None
            if url.drivername != "postgresql+psycopg":
                raise ValueError("use a postgresql+psycopg database URL")
            return url
        if not (self.database_name and self.database_user and self.database_password):
            raise ValueError("set DATABASE_URL or provide database name, user and password")
        return URL.create(
            "postgresql+psycopg",
            username=self.database_user,
            password=self.database_password.get_secret_value(),
            host=self.database_host,
            port=self.database_port,
            database=self.database_name,
        )

    @model_validator(mode="after")
    def validate_database(self):
        self.sqlalchemy_url()
        return self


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
