from solution import fizzbuzz


def test_debut():
    assert fizzbuzz(5) == ["1", "2", "Fizz", "4", "Buzz"]


def test_quinze():
    assert fizzbuzz(15)[-1] == "FizzBuzz"


def test_zero():
    assert fizzbuzz(0) == []
