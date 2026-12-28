import random
from jirah import stats as S


def test_known_upper_limits():
    assert abs(S.upper(0, 299) - 0.01) < 1e-4
    assert abs(S.upper(3, 100) - 0.07571) < 1e-4
    assert S.upper(5, 5) == 1.0
    assert S.upper(0, 0) == 1.0


def test_ties_are_let_in_together():
    c, e, bars, wrong, n = S.curve([0.9, 0.9, 0.5], [True, False, True])
    assert list(n) == [2, 3] and list(wrong) == [1, 1]


def test_no_bar_without_enough_proof():
    assert S.certified_bar([0.9] * 200, [True] * 200, 0.01) is None
    assert S.certified_bar([0.9] * 299, [True] * 299, 0.01) == 0.9


def test_the_promise_is_kept():
    """A thousand pretend tunings: the true error behind the bar may be above the promise in at most about 5% of them."""
    r = random.Random(1)
    broken = 0
    for _ in range(1000):
        s = [r.random() for _ in range(700)]
        bar = S.certified_bar(s, [r.random() > 0.06 * (1 - x) ** 2 for x in s], 0.01)
        if bar is not None:
            broken += 0.06 * (1 - bar) ** 2 / 3 > 0.01  # the true share of wrong answers above this bar
    assert broken <= 65


def test_auc():
    assert S.auc([0.9, 0.8, 0.2], [True, True, False]) == 1
    assert S.auc([0.5, 0.5], [True, False]) == 0.5
    assert S.auc([0.1, 0.9], [True, False]) == 0


def test_one_early_mistake_does_not_end_the_search():
    """The surest answer of all is wrong, the next 999 are right. A walk that starts at the strictest bar would stop there."""
    assert S.certified_bar([1 - i / 1000 for i in range(1000)], [False] + [True] * 999, 0.01) is not None
