"""Runtime settings loaded from env / backend/.env."""
from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_prefix="", extra="ignore")

    env: str = "dev"
    data_dir: Path = REPO_DIR / "data"
    var_dir: Path = BACKEND_DIR / "var"

    # Primary datasources (read-only); id -> sqlite path or SQLAlchemy URL
    primary_db_url: str = f"sqlite:///{REPO_DIR / 'data' / 'textql_retail.sqlite'}"
    school_db_url: str = f"sqlite:///{REPO_DIR / 'data' / 'school.sqlite'}"
    postgres_test_url: str | None = None
    mysql_test_url: str | None = None

    # Vector DB (Pinecone, cosine) and MySQL workspace server
    pinecone_api_key: SecretStr | None = None
    pinecone_index: str = "textql"
    pinecone_cloud: str = "aws"
    pinecone_region: str = "us-east-1"
    mysql_url: str | None = None  # server URL without a database, e.g. mysql+pymysql://user:pw@127.0.0.1:3306

    # LLM (Groq via init_chat_model)
    groq_api_key: SecretStr | None = None
    llm_model: str = "groq:openai/gpt-oss-120b"
    llm_model_cheap: str = "groq:openai/gpt-oss-20b"
    llm_model_fallback: str = "groq:qwen/qwen3.8-27b"
    vision_model: str = "qwen/qwen3.8-27b"
    prompt_guard_model: str | None = "meta-llama/llama-prompt-guard-2-86m"  # extra injection classifier
    llm_max_tokens: int = 2048
    run_token_budget: int = 60_000

    # SQL safety
    sql_timeout_s: float = 10.0
    sql_max_rows: int = 1000
    approval_row_threshold: int = 400_000
    max_retries: int = 3
    max_tables: int = 7

    # Security
    jwt_secret: SecretStr | None = None
    jwt_ttl_min: int = 480
    admin_username: str = "admin"
    # HTTP MCP transport: binds to loopback; set MCP_PUBLIC_HOST to the tunnel hostname when exposing it
    mcp_http_host: str = "127.0.0.1"
    mcp_http_port: int = 8765
    mcp_public_host: str | None = None
    ssh_port: int = 2222  # real SSH console, loopback only; 0 turns it off
    admin_password: SecretStr | None = None
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    cookie_secure: bool = False
    enterprise_workspaces: bool = True
    rate_limit: str = "60/minute"
    ask_rate_limit: str = "20/minute"
    max_upload_mb: int = 20
    pii_masking: bool = True
    web_access_enabled: bool = True
    max_sandboxes_per_user: int = 10
    max_sandbox_mb: int = 200

    @property
    def sandboxes_dir(self) -> Path:
        return self.var_dir / "sandboxes"

    @property
    def templates_dir(self) -> Path:
        return self.data_dir / "templates"

    @property
    def uploads_dir(self) -> Path:
        return self.var_dir / "uploads"

    @property
    def app_db_url(self) -> str:
        return f"sqlite:///{self.var_dir / 'textql.db'}"

    @property
    def checkpoint_db(self) -> Path:
        return self.var_dir / "checkpoints.db"

    @property
    def memory_db(self) -> Path:
        return self.var_dir / "memory.db"

    @property
    def llm_cache_db(self) -> Path:
        return self.var_dir / "llm_cache.db"

    @property
    def retrieval_dir(self) -> Path:
        return self.var_dir / "retrieval"

    @property
    def llm_enabled(self) -> bool:
        return bool(self.groq_api_key and self.groq_api_key.get_secret_value())

    def resolved_jwt_secret(self) -> str:
        # Persist a generated secret so sessions survive restarts
        if self.jwt_secret:
            return self.jwt_secret.get_secret_value()
        path = self.var_dir / ".jwt_secret"
        if not path.exists():
            self.var_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(secrets.token_urlsafe(48))
            path.chmod(0o600)
        return path.read_text().strip()


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    for d in (s.var_dir, s.sandboxes_dir, s.uploads_dir):
        d.mkdir(parents=True, exist_ok=True)
    return s
