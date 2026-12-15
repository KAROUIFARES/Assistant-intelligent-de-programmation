from solution import jour_suivant


def test_jour_ordinaire():
    assert jour_suivant("14/07/2025") == "15/07/2025"


def test_fin_de_mois_30_et_31():
    assert jour_suivant("30/04/2025") == "01/05/2025"
    assert jour_suivant("31/01/2025") == "01/02/2025"


def test_fin_annee():
    assert jour_suivant("31/12/2025") == "01/01/2026"


def test_fevrier_bissextile():
    assert jour_suivant("28/02/2024") == "29/02/2024"
    assert jour_suivant("29/02/2024") == "01/03/2024"


def test_fevrier_non_bissextile():
    assert jour_suivant("28/02/2025") == "01/03/2025"


def test_siecles():
    assert jour_suivant("28/02/1900") == "01/03/1900"   # 1900 n'est pas bissextile
    assert jour_suivant("28/02/2000") == "29/02/2000"   # 2000 l'est
