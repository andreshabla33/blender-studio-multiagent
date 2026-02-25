"""Clasificador de prompts para determinar qué técnicas de modelado inyectar.

Usa keywords + heurísticas para clasificar el prompt del usuario en categorías:
- organico (cara, cuerpo, animal, criatura)
- arquitectura (edificio, torre, casa, puente)
- vehiculo (coche, moto, nave, avión)
- mueble (silla, mesa, estante, cama)
- abstracto (escultura, forma, patrón)

Cada categoría tiene subcategorías para mayor precisión.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class PromptClassification:
    """Resultado de clasificación de un prompt."""
    categoria: str          # 'organico', 'arquitectura', 'vehiculo', 'mueble', 'abstracto'
    subcategorias: list[str]  # ['cara', 'materiales'] — puede tener varias
    confianza: float        # 0.0-1.0

    def db_categories(self) -> list[str]:
        """Retorna lista de categorías + subcategorías para buscar en BD."""
        return [self.categoria] + self.subcategorias


# ── Reglas de clasificación ──────────────────────────────────

_CATEGORY_RULES: dict[str, dict[str, list[str]]] = {
    "organico": {
        "_keywords": [
            "cara", "rostro", "face", "cabeza", "head", "mono", "monkey",
            "animal", "criatura", "creature", "personaje", "character",
            "humano", "human", "cuerpo", "body", "gato", "cat", "perro", "dog",
            "pájaro", "bird", "dragón", "dragon", "alien", "dinosaurio",
            "capuchino", "gorila", "león", "elefante", "oso", "bear",
            "pixar", "cartoon", "realista", "realistic", "expresivo",
            "ojos", "eyes", "nariz", "nose", "boca", "mouth", "orejas", "ears",
            "pelaje", "fur", "piel", "skin", "pelo", "hair",
            "orgánico", "organic", "escultura", "sculpture",
        ],
        "cara": [
            "cara", "rostro", "face", "cabeza", "head", "ojos", "eyes",
            "nariz", "nose", "boca", "mouth", "orejas", "ears",
            "cejas", "brows", "párpados", "eyelids", "hocico", "muzzle",
            "mandíbula", "jaw", "frente", "forehead",
        ],
        "cuerpo": [
            "cuerpo", "body", "torso", "piernas", "legs", "brazos", "arms",
            "manos", "hands", "pies", "feet", "cola", "tail",
            "completo", "full body", "entero",
        ],
        "materiales": [
            "material", "textura", "texture", "pelaje", "fur", "piel", "skin",
            "bump", "noise", "procedural", "subsurface", "shader",
        ],
    },
    "arquitectura": {
        "_keywords": [
            "edificio", "building", "torre", "tower", "casa", "house",
            "puente", "bridge", "castillo", "castle", "iglesia", "church",
            "rascacielos", "skyscraper", "templo", "temple", "arco", "arch",
            "columna", "column", "escalera", "stairs", "pared", "wall",
            "techo", "roof", "ventana", "window", "puerta", "door",
            "fachada", "facade", "eiffel", "pirámide", "pyramid",
        ],
    },
    "vehiculo": {
        "_keywords": [
            "coche", "car", "auto", "camión", "truck", "moto", "motorcycle",
            "bicicleta", "bicycle", "avión", "airplane", "nave", "ship",
            "barco", "boat", "tren", "train", "cohete", "rocket",
            "helicóptero", "helicopter", "tanque", "tank", "rueda", "wheel",
        ],
    },
    "mueble": {
        "_keywords": [
            "silla", "chair", "mesa", "table", "escritorio", "desk",
            "cama", "bed", "estante", "shelf", "sofá", "sofa", "couch",
            "armario", "cabinet", "lámpara", "lamp", "banco", "bench",
        ],
    },
}


def clasificar_prompt(prompt: str) -> PromptClassification:
    """Clasifica un prompt de usuario en categoría + subcategorías.

    Args:
        prompt: Texto del prompt del usuario.

    Returns:
        PromptClassification con categoría, subcategorías y confianza.
    """
    prompt_lower = prompt.lower()
    # Remove accents for matching
    prompt_normalized = _normalize(prompt_lower)

    best_category = "abstracto"
    best_score = 0
    subcategorias: list[str] = []

    for categoria, rules in _CATEGORY_RULES.items():
        keywords = rules.get("_keywords", [])
        score = sum(1 for kw in keywords if kw in prompt_normalized)

        if score > best_score:
            best_score = score
            best_category = categoria

            # Check subcategories
            subcategorias = []
            for sub_name, sub_keywords in rules.items():
                if sub_name.startswith("_"):
                    continue
                sub_score = sum(1 for kw in sub_keywords if kw in prompt_normalized)
                if sub_score >= 1:  # at least 1 keyword match for subcategory
                    subcategorias.append(sub_name)

    # Confianza basada en cantidad de matches
    confianza = min(best_score / 5.0, 1.0) if best_score > 0 else 0.1

    return PromptClassification(
        categoria=best_category,
        subcategorias=subcategorias,
        confianza=confianza,
    )


def _normalize(text: str) -> str:
    """Remove common accent characters for keyword matching."""
    replacements = {
        "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u",
        "ñ": "n", "ü": "u",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text
