from solution import fizzbuzz


def test_debut():
    assert fizzbuzz(5) == ["1", "2", "Fizz", "4", "Buzz"]


def test_volontairement_faux():
    # FAUX exprès : 15 doit donner "FizzBuzz", pas "Fizz"
    assert fizzbuzz(15)[-1] == "Fizz"
