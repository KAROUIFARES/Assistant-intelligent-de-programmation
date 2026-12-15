"""Fonctions utilitaires : extraire du code ou du JSON d'une réponse de LLM."""
import json
import re

_BLOC_CODE = re.compile(r"```(?:python|py)?[ \t]*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def extraire_code(texte: str) -> str:
    """Retourne le contenu du premier bloc ```python ... ```, sinon le texte entier."""
    blocs = _BLOC_CODE.findall(texte)
    if blocs:
        return blocs[0].strip() + "\n"
    return texte.strip() + "\n"


def extraire_json(texte: str) -> dict:
    """Retourne le premier objet JSON trouvé dans le texte, ou {} si aucun."""
    texte = re.sub(r"```(?:json)?", "", texte)
    debut, fin = texte.find("{"), texte.rfind("}")
    if debut == -1 or fin <= debut:
        return {}
    try:
        return json.loads(texte[debut : fin + 1])
    except json.JSONDecodeError:
        return {}
