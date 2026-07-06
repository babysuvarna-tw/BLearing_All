from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./remidio.db"
    UPLOAD_DIR: str = "./uploads"

    OPENAI_API_KEY: str = ""

    GITHUB_TOKEN: str = ""
    GITHUB_MCP_URL: str = "http://localhost:8080"

    JIRA_BASE_URL: str = ""
    JIRA_API_TOKEN: str = ""
    JIRA_EMAIL: str = ""

    CIRCLECI_TOKEN: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
