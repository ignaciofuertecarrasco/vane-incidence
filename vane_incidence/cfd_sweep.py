"""CFD of the LS-89 cascade at off-design inlet angles.

Two sweeps, both with the TurboAI set-up (coarse mesh, k-omega SST):

* ``aero``: wind-tunnel conditions of the surrogate data set (P0 1.6 bar, T0 420 K, exit Mach 0.9),
  inlet angle from -20 to +20 deg (relative to the design, axial inflow) in 5 deg steps. Loss, exit angle, mass flow and the wall loading.
* ``thermal``: engine conditions (P0 10 bar, T0 1600 K, exit Mach 0.9), one inlet angle per call.
  Adiabatic wall temperature and heat transfer coefficient (adiabatic + isothermal run at 1100 K,
  viscous heating included), i.e. the hot-gas table that the vane FEA reads.

    bash scripts/run.sh python -m vane_incidence.cfd_sweep aero --workers 8
    bash scripts/run.sh python -m vane_incidence.cfd_sweep thermal --alpha -20

Each case is skipped if its results already exist, so an interrupted sweep can simply be restarted.
"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from vane_incidence import DATA

AERO_ANGLES = list(range(-20, 21, 5))   # design incidence is 0 deg (axial inflow)
THERMAL_ANGLES = [-20, -10, 0, 10, 20]
AERO = dict(P0=1.6e5, T0=420.0, M2is=0.9)
ENGINE = dict(P0=10e5, T0=1600.0, M2is=0.9, wall_T=1100.0)


def _aero_one(alpha: int, iters: int = 3000):
    from turboai.cfd.case import CaseParams, build_case, run_case
    from turboai.config import PROFILE, RUNS
    from turboai.dataset.phase1_campaign import base_mesh
    from turboai.flow import p_out_from_M2is
    from turboai.post.post import export_fields, postprocess

    name = f"a{alpha:+03d}"
    out = DATA / "aero" / name
    if (out / "scalars.json").exists():
        return name, "skipped"
    t0 = time.time()
    case = RUNS / "incidence" / name
    params = CaseParams(P0=AERO["P0"], T0=AERO["T0"], p_out=float(p_out_from_M2is(AERO["P0"], AERO["M2is"])),
                        alpha_in_deg=float(alpha), n_iter=iters, write_interval=iters)
    build_case(case, None, params, mesh_from=base_mesh("coarse"))
    run_case(case, 1)
    postprocess(case, PROFILE)
    export_fields(case)                      # Mach field, kept outside the repository (animations)
    out.mkdir(parents=True, exist_ok=True)
    for f in ("scalars.json", "wall.csv"):
        (out / f).write_bytes((case / "results" / f).read_bytes())
    return name, f"ok in {time.time() - t0:.0f} s"


def aero(workers: int = 8):
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for name, status in ex.map(_aero_one, AERO_ANGLES):
            print(name, status, flush=True)


def stagnation(s, p):
    """Surface position of the stagnation point: maximum wall pressure near the leading edge (|s| < 15 mm)."""
    near = np.abs(s) < 0.015
    return float(s[near][np.argmax(p[near])])


def thermal(alpha: int):
    from turboai import api

    out = DATA / "thermal" / f"a{alpha:+03d}"
    if (out / "summary.json").exists():
        print(out.name, "skipped")
        return
    t0 = time.time()
    r = api.aerothermal(alpha=float(alpha), **ENGINE)
    out.mkdir(parents=True, exist_ok=True)
    cols = ["x", "y", "s", "side", "p", "Mis", "T_aw", "q", "h"]
    np.savetxt(out / "hot_gas.csv", np.column_stack([r[c] for c in cols]), delimiter=",",
               header=",".join(cols), comments="", fmt="%.8g")
    summary = dict(alpha_in_deg=alpha, **ENGINE, mdot_per_m=r["mdot_per_m"],
                   s_stagnation_m=stagnation(r["s"], r["p"]),
                   scalars={k: v for k, v in r["scalars"].items() if isinstance(v, (int, float))},
                   wall_time_s=round(time.time() - t0))
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(out.name, f"ok in {summary['wall_time_s']} s", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("sweep", choices=["aero", "thermal"])
    ap.add_argument("--workers", type=int, default=8, help="aero: cases run at the same time")
    ap.add_argument("--alpha", type=int, help="thermal: inlet angle [deg]")
    a = ap.parse_args()
    if a.sweep == "aero":
        aero(a.workers)
    else:
        thermal(a.alpha)
