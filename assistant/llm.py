"""Création du modèle de langage et client avec cache disque."""
import hashlib
import json
import os
from pathlib import Path

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.rate_limiters import InMemoryRateLimiter

from .config import Config


def creer_llm(cfg: Config) -> BaseChatModel:
    """Retourne le modèle choisi dans la configuration (Gemini ou Ollama)."""
    if cfg.provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        if not os.getenv("GOOGLE_API_KEY"):
            raise RuntimeError("GOOGLE_API_KEY manquante : ajoute-la dans le fichier .env")
        # Limiteur : au plus N requêtes par minute, pour respecter l'offre gratuite
        limiteur = InMemoryRateLimiter(
            requests_per_second=cfg.requetes_par_minute / 60,
            check_every_n_seconds=0.2,
            max_bucket_size=1,
        )
        return ChatGoogleGenerativeAI(
            model=cfg.gemini_model,
            temperature=cfg.temperature,
            max_retries=cfg.max_retries,  # réessaie automatiquement (erreur 429, réseau)
            rate_limiter=limiteur,
        )
    if cfg.provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(model=cfg.ollama_model, temperature=cfg.temperature)
    raise ValueError(f"Fournisseur inconnu : {cfg.provider!r} (attendu : gemini ou ollama)")


def texte_de(contenu) -> str:
    """Certains modèles renvoient une liste de morceaux au lieu d'une chaîne."""
    if isinstance(contenu, str):
        return contenu
    morceaux = []
    for part in contenu:
        if isinstance(part, str):
            morceaux.append(part)
        elif isinstance(part, dict) and part.get("type") == "text":
            morceaux.append(part.get("text", ""))
    return "".join(morceaux)


class ClientLLM:
    """Envoie un prompt au modèle et garde les réponses en cache sur le disque.

    Le cache évite de payer (ou de consommer le quota) deux fois la même question
    quand on relance le même problème pendant le débogage.
    """

    def __init__(self, llm: BaseChatModel, dossier_cache: str | None = None):
        self.llm = llm
        self.nb_appels = 0          # appels réellement envoyés au modèle
        self.cache = Path(dossier_cache) if dossier_cache else None
        if self.cache:
            self.cache.mkdir(parents=True, exist_ok=True)

    def _cle(self, systeme: str, utilisateur: str) -> str:
        modele = getattr(self.llm, "model", None) or type(self.llm).__name__
        brut = json.dumps([str(modele), systeme, utilisateur], ensure_ascii=False)
        return hashlib.sha256(brut.encode("utf-8")).hexdigest()

    def demander(self, systeme: str, utilisateur: str) -> str:
        fichier = self.cache / f"{self._cle(systeme, utilisateur)}.json" if self.cache else None
        if fichier and fichier.exists():
            return json.loads(fichier.read_text(encoding="utf-8"))["reponse"]

        reponse = self.llm.invoke([SystemMessage(content=systeme), HumanMessage(content=utilisateur)])
        self.nb_appels += 1
        texte = texte_de(reponse.content)

        if fichier:
            fichier.write_text(json.dumps({"reponse": texte}, ensure_ascii=False), encoding="utf-8")
        return texte
