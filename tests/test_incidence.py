"""Post-processing helpers, and the published numbers when the results are present."""
import json

import numpy as np
import pytest

from vane_incidence import RESULTS
from vane_incidence.cfd_sweep import AERO_ANGLES, THERMAL_ANGLES, stagnation
from vane_incidence.extrapolation import LE, _loading_errors


def test_sweeps_cover_the_training_range_and_beyond():
    assert min(AERO_ANGLES) == -20 and max(AERO_ANGLES) == 20 and 0 in AERO_ANGLES
    assert set(THERMAL_ANGLES) <= set(AERO_ANGLES)


def test_stagnation_point_is_the_pressure_maximum_near_the_leading_edge():
    s = np.linspace(-0.05, 0.05, 1001)
    p = 1e5 * (1 - (s - 0.002) ** 2 / 0.01)
    p[s > 0.03] = 2e5                       # a higher pressure far from the leading edge is ignored
    assert stagnation(s, p) == pytest.approx(0.002, abs=1e-4)


def test_loading_errors_split_leading_edge_and_rest():
    xs = np.linspace(0, 1, 101)
    truth = np.zeros(2 * len(xs))
    pred = truth.copy()
    pred[:len(xs)][xs < LE] = 0.5            # error only at the suction-side leading edge
    mae, mae_le, mae_rest, mis_min = _loading_errors(pred, truth, xs)
    assert mae_rest == 0 and mae_le > 0 and mis_min == 0


@pytest.mark.skipif(not (RESULTS / "extrapolation.json").exists(), reason="results not present")
def test_published_extrapolation_results_are_consistent():
    ex = json.loads((RESULTS / "extrapolation.json").read_text())
    inside = [c for c in ex["cases"] if c["in_training_range"]]
    assert inside and all(abs(c["published"]["zeta"]["error"]) < 2e-3 for c in inside)
