from assistant.sandbox import executer_tests

TESTS = "from solution import carre\n\ndef test_carre():\n    assert carre(3) == 9\n"


def test_code_correct():
    r = executer_tests("def carre(x):\n    return x * x\n", TESTS)
    assert r.reussi and r.nb_reussis == 1


def test_code_faux():
    r = executer_tests("def carre(x):\n    return x + x\n", TESTS)
    assert not r.reussi and r.nb_echoues == 1


def test_erreur_de_syntaxe():
    r = executer_tests("def carre(x)\n    return x\n", TESTS)
    assert not r.reussi


def test_boucle_infinie_coupee():
    r = executer_tests("def carre(x):\n    while True:\n        pass\n", TESTS, timeout=3)
    assert r.delai_depasse and not r.reussi
