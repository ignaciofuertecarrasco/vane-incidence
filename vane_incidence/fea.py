"""Metal temperature of the cooled vane at each off-design inlet angle.

Each hot-gas table from ``cfd_sweep thermal`` is handed to the vane-thermomech chain (CadQuery, gmsh,
CalculiX thermal + coolant model, static, modal) for the baseline cooling design, on the mesh used for the
vane-thermomech design sweep. Besides the usual
quantities, the leading-edge metal temperature is extracted: the mean over the hot-gas surface within
3 mm of the leading edge, at mid-span.

Runs in the vane-thermomech environment (it does not need OpenFOAM or turboai):

    python -m vane_incidence.fea --threads 4
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from vane_incidence import DATA, RESULTS

LE_BAND = 3e-3        # [m] from the leading edge
KEEP = ("T_max", "T_mean", "vm_p99_core", "f1", "Q_gas_W", "energy_balance_rel", "T_max_xyz")


def leading_edge_temperature(fields: dict, span: float) -> float:
    xyz, T = fields["xyz"].astype(float), fields["T"].astype(float)
    tris = fields["outer_tris"]
    outer = np.unique(tris)
    x_le = xyz[outer, 0].min()
    near = outer[(xyz[outer, 0] < x_le + LE_BAND) & (np.abs(xyz[outer, 2] - 0.5 * span) < 0.1 * span)]
    return float(T[near].mean())


def run(alpha: int, work_root: Path, threads: int):
    from vanefea.analysis import VaneCase, run_vane
    from vanefea.campaign import MESH
    from vanefea.loads import ExternalBC

    src = DATA / "thermal" / f"a{alpha:+03d}"
    out = RESULTS / "fea" / src.name
    if (out / "qois.json").exists():
        print(src.name, "skipped")
        return
    tab = np.genfromtxt(src / "hot_gas.csv", delimiter=",", names=True)
    summary = json.loads((src / "summary.json").read_text())
    ext = ExternalBC.from_arrays(tab["x"], tab["y"], tab["p"], tab["T_aw"], tab["h"], summary["mdot_per_m"])
    case = VaneCase(**MESH)          # the design-sweep mesh of vane-thermomech (within 0.6 % of the finest)
    work = work_root / src.name
    q = run_vane(case, work, threads=threads, keep_fields=True, external=ext)
    f = dict(np.load(work / "fields.npz"))
    res = {k: q[k] for k in KEEP}
    res.update(alpha_in_deg=alpha, T_leading_edge=leading_edge_temperature(f, case.span))
    out.mkdir(parents=True, exist_ok=True)
    (out / "qois.json").write_text(json.dumps(res, indent=1))
    np.savez_compressed(out / "midspan.npz", xy=f["mid_xy"], T=f["mid_T"], hole_xy=f["hole_xy"], hole_d=f["hole_d"])
    print(src.name, f"T_mean {res['T_mean']:.1f} K, T_LE {res['T_leading_edge']:.1f} K, T_max {res['T_max']:.1f} K")


if __name__ == "__main__":
    from vane_incidence.cfd_sweep import THERMAL_ANGLES

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--alpha", type=int, nargs="*", default=THERMAL_ANGLES)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--work", default="/tmp/vane_incidence")
    a = ap.parse_args()
    for al in a.alpha:
        run(al, Path(a.work), a.threads)
