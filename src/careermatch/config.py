from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = Field(
        default="CareerMatch AI",
        min_length=1,
        validation_alias="CAREERMATCH_APP_NAME",
    )
    upload_limit_mb: int = Field(
        default=5,
        gt=0,
        validation_alias="CAREERMATCH_UPLOAD_LIMIT_MB",
    )
    jooble_api_key: SecretStr | None = Field(default=None, validation_alias="JOOBLE_API_KEY")
