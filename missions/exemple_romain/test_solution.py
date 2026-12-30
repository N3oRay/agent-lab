import pytest
from solution import romain


@pytest.mark.parametrize("n,attendu", [(1, "I"), (4, "IV"), (1997, "MCMXCVII"), (3999, "MMMCMXCIX")])
def test_conversion(n, attendu):
    assert romain(n) == attendu


@pytest.mark.parametrize("n", [0, 4000])
def test_hors_limites(n):
    with pytest.raises(ValueError):
        romain(n)
