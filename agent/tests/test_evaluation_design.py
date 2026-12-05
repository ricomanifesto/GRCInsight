import math
from typing import Any, cast

import pytest

from core.evaluation_design import (
    census_cost_decision,
    half_width,
    labeling_budget_table,
    required_sample_size,
)


@pytest.mark.parametrize(
    ("epsilon", "delta", "two_sided", "one_sided"),
    [(0.05, 0.05, 738, 600)],
)
def test_hoeffding_sample_sizes_match_pinned_values(epsilon, delta, two_sided, one_sided):
    assert required_sample_size(epsilon, delta).hoeffding_n == two_sided
    assert required_sample_size(epsilon, delta, sided="one").hoeffding_n == one_sided


def test_small_population_recommends_census():
    design = required_sample_size(0.10, 0.05, sided="one", population=71)
    assert design.hoeffding_n == 150
    assert design.serfling_n is not None and design.serfling_n <= 71
    assert design.recommendation == "census"


def test_serfling_size_is_smallest_n_meeting_the_bound():
    design = required_sample_size(0.05, 0.05, population=10_000)
    assert design.serfling_n is not None
    assert design.serfling_n < design.hoeffding_n
    assert design.recommendation == "sample"
    assert half_width(design.serfling_n, 0.05, population=10_000) <= 0.05
    assert half_width(design.serfling_n - 1, 0.05, population=10_000) > 0.05


def test_half_width_matches_pinned_values():
    assert half_width(20, 0.05) == pytest.approx(0.304, abs=5e-4)
    assert half_width(600, 0.05, sided="one") == pytest.approx(0.050, abs=5e-4)


def test_serfling_half_width_shrinks_to_zero_for_a_census():
    assert half_width(20, 0.05, sided="one", population=71) == pytest.approx(0.234, abs=5e-4)
    assert half_width(50, 0.05, sided="one", population=71) == pytest.approx(0.096, abs=5e-4)
    assert half_width(71, 0.05, sided="one", population=71) == 0.0


def test_census_cost_decision_uses_explicit_ceiling():
    within = census_cost_decision(71, 0.02, 2.0)
    assert within.estimated_cost == pytest.approx(1.42)
    assert within.recommendation == "census"
    over = census_cost_decision(500, 0.02, 2.0)
    assert over.estimated_cost == pytest.approx(10.0)
    assert over.recommendation == "sample"
    assert census_cost_decision(10, 0.0, 0.0).recommendation == "census"


def test_labeling_budget_table_maps_counts_to_one_sided_bounds():
    table = labeling_budget_table([20, 150, 600], 0.05)
    assert list(table) == [20, 150, 600]
    assert table[600] == pytest.approx(0.050, abs=5e-4)
    assert table[150] == pytest.approx(math.sqrt(math.log(1 / 0.05) / 300))
    assert labeling_budget_table([20], 0.05, sided="two")[20] == pytest.approx(0.304, abs=5e-4)


@pytest.mark.parametrize(
    "call",
    [
        lambda: required_sample_size(0, 0.05),
        lambda: required_sample_size(0.05, 0),
        lambda: required_sample_size(0.05, 0.05, sided=cast(Any, "both")),
        lambda: required_sample_size(0.05, 0.05, population=0),
        lambda: half_width(0, 0.05),
        lambda: half_width(10, 1.5),
        lambda: half_width(10, 0.05, population=9),
        lambda: census_cost_decision(10, -0.01, 1.0),
        lambda: census_cost_decision(0, 0.01, 1.0),
        lambda: labeling_budget_table([], 0.05),
        lambda: labeling_budget_table([0], 0.05),
    ],
)
def test_invalid_design_inputs_raise(call):
    with pytest.raises(ValueError):
        call()
