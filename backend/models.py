"""Modelos Pydantic para requests del API."""

from __future__ import annotations

from pydantic import BaseModel


class ApiKeysUpdate(BaseModel):
    """Actualización de API keys desde el frontend (BYOK)."""
    anthropic: str | None = None
    openai: str | None = None
    openrouter: str | None = None
    google: str | None = None
    ollama_url: str | None = None


class ModelConfig(BaseModel):
    """Configuración del modelo preferido."""
    preferred: str = "claude-sonnet-4-20250514"
    fallback: str = "gpt-4o"


class ExecutePythonRequest(BaseModel):
    """Request para ejecutar código Python en Blender."""
    code: str


class CreateObjectRequest(BaseModel):
    """Request para crear un objeto."""
    obj_type: str
    name: str = ""
    location_x: float = 0.0
    location_y: float = 0.0
    location_z: float = 0.0


class ApplyMaterialRequest(BaseModel):
    """Request para aplicar material."""
    object_name: str
    color_r: float = 0.8
    color_g: float = 0.8
    color_b: float = 0.8
    metallic: float = 0.0
    roughness: float = 0.5
    material_name: str = ""


class ChatMessage(BaseModel):
    """Mensaje del chat."""
    message: str
    mode: str = "direct"
