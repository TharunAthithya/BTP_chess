import json
import re
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

logger = logging.getLogger("chess_coach_knowledge")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CONCEPTS_FILE = DATA_DIR / "chess_concepts.json"

_CONCEPTS_CACHE: Optional[Dict[str, Dict[str, str]]] = None


def load_chess_concepts() -> Dict[str, Dict[str, str]]:
    """
    Loads chess concepts from backend/data/chess_concepts.json.
    Caches in memory for instant reuse.
    """
    global _CONCEPTS_CACHE
    if _CONCEPTS_CACHE is not None:
        return _CONCEPTS_CACHE

    if not CONCEPTS_FILE.exists():
        logger.error(f"Chess concepts database not found at {CONCEPTS_FILE}")
        return {}

    try:
        with open(CONCEPTS_FILE, "r", encoding="utf-8") as f:
            _CONCEPTS_CACHE = json.load(f)
            logger.info(f"Loaded {len(_CONCEPTS_CACHE)} chess concepts into knowledge base.")
            return _CONCEPTS_CACHE
    except Exception as e:
        logger.error(f"Failed to parse {CONCEPTS_FILE}: {e}")
        return {}


def _normalize_key(name: str) -> str:
    """Normalizes concept string (e.g. 'Passed Pawn' -> 'passed_pawn')."""
    return name.lower().strip().replace(" ", "_").replace("-", "_")


def get_concept_explanation(concept_name: str, level: str = "intermediate") -> Optional[str]:
    """
    Retrieves canonical concept explanation for specified difficulty level (beginner, intermediate, advanced).
    Prevents Gemini from regenerating identical concept definitions.
    """
    concepts = load_chess_concepts()
    key = _normalize_key(concept_name)

    if key not in concepts:
        # Try matching by friendly name
        for k, v in concepts.items():
            if _normalize_key(v.get("name", "")) == key:
                key = k
                break

    if key not in concepts:
        return None

    lvl = level.lower().strip()
    if lvl not in ["beginner", "intermediate", "advanced"]:
        lvl = "intermediate"

    concept_data = concepts[key]
    return concept_data.get(lvl) or concept_data.get("intermediate") or concept_data.get("beginner")


def detect_concepts(text: str) -> List[str]:
    """
    Scans text for occurrences of registered chess concepts.
    Returns list of matched concept keys.
    """
    concepts = load_chess_concepts()
    text_lower = text.lower()
    matched = []

    for key, data in concepts.items():
        name_lower = data.get("name", "").lower()
        key_readable = key.replace("_", " ")
        if name_lower in text_lower or key_readable in text_lower:
            matched.append(key)

    return matched


def get_all_concepts_for_level(level: str = "intermediate") -> Dict[str, str]:
    """
    Returns a dictionary of all concept names mapped to their level-specific explanations.
    """
    concepts = load_chess_concepts()
    lvl = level.lower().strip()
    if lvl not in ["beginner", "intermediate", "advanced"]:
        lvl = "intermediate"

    return {
        data["name"]: data.get(lvl, data.get("intermediate"))
        for key, data in concepts.items()
    }


def inject_knowledge_context(prompt_text: str, level: str = "intermediate") -> str:
    """
    Detects relevant concepts mentioned in the prompt text and appends
    canonical Knowledge Base definitions to ensure Gemini uses pre-verified explanations.
    """
    detected_keys = detect_concepts(prompt_text)
    if not detected_keys:
        return prompt_text

    explanations = []
    concepts = load_chess_concepts()
    for key in detected_keys:
        data = concepts[key]
        name = data.get("name", key)
        exp = get_concept_explanation(key, level)
        if exp:
            explanations.append(f"- **{name}**: {exp}")

    if not explanations:
        return prompt_text

    knowledge_header = "\n\n### CHESS KNOWLEDGE BASE REFERENCE (DO NOT REINVENT THESE DEFINITIONS):\n"
    knowledge_body = "\n".join(explanations)
    return f"{prompt_text}{knowledge_header}{knowledge_body}"
