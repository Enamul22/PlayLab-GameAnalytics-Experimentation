import pytest

from playlab.design import plan
from playlab.statistics import balance, compare, decide, pp


@pytest.mark.parametrize(
    "tc,tn,cc,cn",
    [
        (0, 1, 0, 1),
        (1, 1, 1, 1),
        (0, 10, 10, 10),
        (10, 10, 0, 10),
        (1, 3, 2, 7),
        (2500, 10000, 2400, 10000),
    ],
)
def test_score_intervals_at_boundaries(tc, tn, cc, cn):
    r = compare(tc, tn, cc, cn)
    assert -1 <= r["low"] <= r["difference"] <= r["high"] <= 1
    assert r["one_high"] <= r["high"]
    assert 0 <= r["p"] <= 1


def test_empty_and_relative_units():
    assert compare(0, 0, 0, 0)["difference"] is None
    r = compare(22, 100, 20, 100)
    assert r["difference"] == pytest.approx(0.02) and r["relative"] == pytest.approx(0.1)
    assert pp(r["difference"]) == "+2.00 pp"
    assert compare(1, 10, 0, 10)["relative"] is None


@pytest.mark.parametrize(
    "ret,crash,kwargs,expected",
    [
        ((2800, 10000, 2400, 10000), (250, 10000, 250, 10000), {}, "Recommend rollout"),
        ((2000, 10000, 2400, 10000), (250, 10000, 250, 10000), {}, "Keep current version"),
        ((2800, 10000, 2400, 10000), (550, 10000, 250, 10000), {}, "Keep current version"),
        ((2410, 10000, 2400, 10000), (250, 10000, 250, 10000), {}, "Inconclusive"),
        ((2800, 10000, 2400, 10000), (300, 10000, 250, 10000), {}, "Inconclusive"),
        (
            (2800, 10000, 2400, 10000),
            (250, 10000, 250, 10000),
            {"blocked": True},
            "Results blocked",
        ),
        ((2800, 10000, 2400, 10000), (250, 10000, 250, 10000), {"final": False}, "Collecting data"),
        (
            (2800, 10000, 2400, 10000),
            (250, 10000, 250, 10000),
            {"sample_ok": False},
            "Inconclusive",
        ),
    ],
)
def test_policy(ret, crash, kwargs, expected):
    options = dict(final=True)
    options.update(kwargs)
    assert decide(compare(*ret), compare(*crash), **options)[0] == expected


def test_plan_and_srm():
    assert 0 < plan()["minimum_per_arm"] <= 10000
    assert balance(10000, 10000) == 1
    assert balance(100, 1900) < 0.001
