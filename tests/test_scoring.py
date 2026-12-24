import pytest

from bench.scoring import (
    bootstrap_ci,
    clean_prediction,
    exact_match,
    f1_score,
    normalize_answer,
    paired_bootstrap_diff,
    passes_bar,
)


def test_normalize_removes_articles_and_punct():
    assert normalize_answer("The  Eiffel Tower!") == "eiffel tower"


def test_clean_prediction():
    assert clean_prediction('"Mirela Osk."\nBecause…') == "Mirela Osk"


def test_em_f1_basic():
    assert exact_match("eiffel tower", "The Eiffel Tower") == 1.0
    assert f1_score("Eiffel", "Eiffel Tower") == pytest.approx(0.6667, abs=1e-4)


def test_f1_yes_no_mismatch_is_zero():
    assert f1_score("yes", "no") == 0.0
    assert f1_score("yes it is", "yes") == 0.0
    assert f1_score("yes", "Yes.") == 1.0


def test_bootstrap_ci_contains_mean_and_is_deterministic():
    values = [0.0, 1.0, 1.0, 0.5, 0.0, 1.0, 0.25, 0.75]
    first = bootstrap_ci(values)
    second = bootstrap_ci(values)
    assert first == second
    mean, low, high = first
    assert low <= mean <= high


def test_paired_diff_identical_is_zero():
    x = [0.0, 1.0, 0.5, 0.25]
    assert paired_bootstrap_diff(x, x) == (0.0, 0.0, 0.0)


def test_paired_diff_length_mismatch_raises():
    with pytest.raises(ValueError):
        paired_bootstrap_diff([1.0, 0.0], [1.0])


def test_pass_bar():
    assert passes_bar(-1.9, -2.9) is True
    assert passes_bar(-2.1, -2.5) is False
    assert passes_bar(-1.0, -3.0) is False
