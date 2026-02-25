"""Application settings using Pydantic Settings (env vars + .env file)."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """BlenderAgent configuration — loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Blender Connection ──
    blender_host: str = Field(default="localhost", description="Blender addon TCP host")
    blender_port: int = Field(default=9876, description="Blender addon TCP port")

    # ── LLM API Keys (optional — fill only the ones you use) ──
    anthropic_api_key: str = Field(default="", description="Anthropic API key for Claude")
    openai_api_key: str = Field(default="", description="OpenAI API key for GPT models")
    google_api_key: str = Field(default="", description="Google API key for Gemini models")
    openrouter_api_key: str = Field(default="", description="OpenRouter API key for multi-provider access")
    ollama_base_url: str = Field(
        default="http://localhost:11434", description="Ollama base URL for local models"
    )

    # ── Models per Role ──
    planner_model: str = Field(
        default="claude-sonnet-4-20250514",
        description="LLM model for the Planner agent (reasoning & task decomposition)",
    )
    coder_model: str = Field(
        default="gpt-4o",
        description="LLM model for the Coder agent (bpy code generation)",
    )
    verifier_model: str = Field(
        default="gemini/gemini-2.0-flash",
        description="LLM model for the Verifier agent (vision-based verification)",
    )

    # ── RAG ──
    chroma_persist_dir: str = Field(
        default="./data/chroma_db", description="ChromaDB persistence directory"
    )
    embedding_model: str = Field(
        default="all-MiniLM-L6-v2",
        description="Embedding model for RAG (sentence-transformers or ollama/*)",
    )

    # ── MCP Transport ──
    mcp_transport: Literal["stdio", "http"] = Field(
        default="stdio", description="MCP transport mode"
    )
    mcp_http_port: int = Field(default=8080, description="HTTP port when transport=http")

    # ── Agent Settings ──
    max_retries_per_step: int = Field(
        default=3, description="Max retry attempts per step before aborting"
    )
    max_steps_per_task: int = Field(
        default=30, description="Max steps the autonomous agent can execute per task"
    )
    enable_vision_verification: bool = Field(
        default=True, description="Enable viewport screenshot verification after each step"
    )
    enable_rag: bool = Field(default=True, description="Enable RAG context retrieval from bpy docs")
    detail_level: Literal["low", "medium", "high"] = Field(
        default="medium",
        description="Model detail level: 'low' (low-poly, fewer steps), 'medium' (balanced), 'high' (detailed, more steps)",
    )
    edit_mode_threshold: int = Field(
        default=3, description="Min custom objects in scene to trigger edit mode (vs create mode) in planner",
    )
    code_history_max_steps: int = Field(
        default=5, description="Max previous code blocks to include as context for the coder",
    )
    code_truncate_lines: int = Field(
        default=30, description="Max lines per code block before truncation in code history",
    )
    merge_distance: float = Field(
        default=0.0001, description="Distance threshold for merge-by-distance in post-processing",
    )
    low_poly_max_faces: int = Field(
        default=500, description="Max faces per object before auto-decimate in low-poly mode",
    )

    # ── Logging ──
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO", description="Logging level"
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Get cached application settings singleton."""
    return Settings()
