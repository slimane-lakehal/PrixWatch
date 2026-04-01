from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    debug: bool
    collector_interval_hours: int


settings = Settings()


# if __name__ == "__main__":
#     print(settings.database_url)