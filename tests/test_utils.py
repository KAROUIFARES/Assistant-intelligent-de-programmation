from assistant.utils import extraire_code, extraire_json


def test_extraire_code_bloc_python():
    texte = "Voici :\n```python\ndef f():\n    return 1\n```\nFin."
    assert extraire_code(texte) == "def f():\n    return 1\n"


def test_extraire_code_sans_bloc():
    assert extraire_code("def f(): return 1") == "def f(): return 1\n"


def test_extraire_json_avec_texte_autour():
    texte = 'Bien sûr !\n```json\n{"nom_fonction": "somme", "cas_limites": []}\n```'
    assert extraire_json(texte)["nom_fonction"] == "somme"


def test_extraire_json_invalide():
    assert extraire_json("pas de json ici") == {}
