"""Configuration du projet, lue depuis le fichier .env."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    provider: str            # "gemini" ou "ollama"
    gemini_model: str
    ollama_model: str
    temperature: float
    requetes_par_minute: float
    max_retries: int
    max_iterations: int      # nombre maximal de corrections
    timeout_execution: int   # secondes
    dossier_cache: str


def charger_config() -> Config:
    load_dotenv()  # charge les variables du fichier .env dans os.environ
    return Config(
        provider=os.getenv("LLM_PROVIDER", "gemini").strip().lower(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-flash-latest").strip(),
        ollama_model=os.getenv("OLLAMA_MODEL", "qwen2.5-coder:3b").strip(),
        temperature=float(os.getenv("TEMPERATURE", "0")),
        requetes_par_minute=float(os.getenv("REQUETES_PAR_MINUTE", "8")),
        max_retries=int(os.getenv("MAX_RETRIES", "5")),
        max_iterations=int(os.getenv("MAX_ITERATIONS", "5")),
        timeout_execution=int(os.getenv("TIMEOUT_EXECUTION", "10")),
        dossier_cache=os.getenv("DOSSIER_CACHE", ".cache_llm"),
    )
