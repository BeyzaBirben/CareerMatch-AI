from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_UPLOAD_MIB = 5
MAX_PARSER_UPLOAD_MIB = 20


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )

    app_name: str = Field(
        default="CareerMatch AI",
        min_length=1,
        validation_alias="CAREERMATCH_APP_NAME",
    )
    upload_limit_mb: int = Field(
        default=DEFAULT_UPLOAD_MIB,
        gt=0,
        le=MAX_PARSER_UPLOAD_MIB,
        validation_alias="CAREERMATCH_UPLOAD_LIMIT_MB",
    )
    jooble_api_key: SecretStr | None = Field(default=None, validation_alias="JOOBLE_API_KEY")

    @property
    def effective_upload_mib(self) -> int:
        return min(self.upload_limit_mb, DEFAULT_UPLOAD_MIB)
