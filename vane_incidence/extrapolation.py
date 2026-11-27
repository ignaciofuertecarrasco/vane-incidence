"""Do the operating-point surrogates hold outside their training range of inlet angles?

The Gaussian processes of turboai-surrogates were trained on inlet angles between -10 and +10 deg. They are
evaluated here against the CFD sweep from -20 to +20 deg, first as published and then retrained with the
two runs at -20 and +20 deg added, and tested on the angles in between.

    bash scripts/run.sh python -m vane_incidence.extrapolation

Writes results/extrapolation.json; figures are drawn by vane_incidence.figures.
"""
from __future__ import annotations

import json

import numpy as np

from vane_incidence import DATA, RESULTS
from vane_incidence.cfd_sweep import AERO, AERO_ANGLES

SCALARS = ["zeta", "alpha2_deg", "mdot_per_m", "zweifel"]
ADDED = [-20, 20]                             # off-design runs added to the training set
LE = 0.1                                      # leading-edge region for the loading error, x / c_ax < LE


def load_sweep(x_stations):
    from turboai.dataset.phase1_campaign import wall_curves

    rows = []
    for a in AERO_ANGLES:
        d = DATA / "aero" / f"a{a:+03d}"
        if not (d / "scalars.json").exists():
            continue
        s = json.loads((d / "scalars.json").read_text())
        ss, ps = wall_curves(d, x_stations)
        rows.append(dict(alpha=a, **{k: s[k] for k in SCALARS}, mis=np.r_[ss, ps]))
    return rows


def _x(alpha):
    return np.array([[AERO["P0"], AERO["T0"], AERO["M2is"], float(alpha)]])


def _loading_errors(pred, truth, xs):
    n = len(xs)
    err = np.abs(pred - truth)
    le = np.r_[xs < LE, xs < LE]
    return float(err.mean()), float(err[le].mean()), float(err[~le].mean()), float(np.r_[pred[:n], pred[n:]].min())


def main():
    import joblib
    from turboai.ml.surrogates import PODGP, ScalarGP
    from turboai_surrogates import DATA as SDATA, RESULTS as SRESULTS

    d = np.load(SDATA / "bc_v1.npz", allow_pickle=True)
    xs = d["x_stations"]
    tr = d["split"] == "train"
    X, Y = d["X"][tr], d["Y"][tr]
    names = list(d["Y_names"])
    mis = np.c_[d["Mis_SS"], d["Mis_PS"]][tr]
    sweep = load_sweep(xs)
    by_alpha = {r["alpha"]: r for r in sweep}

    published = {k: joblib.load(SRESULTS / "models" / f"gp_{k}.joblib") for k in SCALARS}
    pod_pub = joblib.load(SRESULTS / "models" / "podgp_mis.joblib")

    # retrain with the off-design runs added (same model classes and settings as the published ones)
    add = [by_alpha[a] for a in ADDED if a in by_alpha]
    Xa = np.r_[X, np.vstack([_x(r["alpha"]) for r in add])]
    retrained = {k: ScalarGP().fit(Xa, np.r_[Y[:, names.index(k)], [r[k] for r in add]]) for k in SCALARS}
    pod_re = PODGP(n_modes=8).fit(Xa, np.r_[mis, np.vstack([r["mis"] for r in add])])

    out = []
    for r in sweep:
        x = _x(r["alpha"])
        row = dict(alpha=r["alpha"], in_training_range=abs(r["alpha"]) <= 10, added=r["alpha"] in ADDED)
        for tag, gps, pod in (("published", published, pod_pub), ("retrained", retrained, pod_re)):
            res = {}
            for k in SCALARS:
                m, s = gps[k].predict(x)
                res[k] = dict(cfd=r[k], mean=float(m[0]), std=float(s[0]), error=float(m[0] - r[k]))
            mp = pod.predict(x, return_std=False)[0]
            mae, mae_le, mae_rest, mis_min = _loading_errors(mp, r["mis"], xs)
            res["loading"] = dict(mae=mae, mae_leading_edge=mae_le, mae_rest=mae_rest, min_predicted_mis=mis_min)
            res["mis_curve"] = mp.round(4).tolist()
            row[tag] = res
        row["cfd_mis_curve"] = r["mis"].round(4).tolist()
        out.append(row)

    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "extrapolation.json").write_text(json.dumps(dict(x_stations=xs.round(5).tolist(), added=ADDED,
                                                                cases=out), indent=1))
    print(f"{'alpha':>6} {'zeta CFD':>9} {'GP pub':>9} {'2 sigma':>8} {'GP re':>9}  LE loading MAE pub / re")
    for c in out:
        z = c["published"]["zeta"]
        print(f"{c['alpha']:+6d} {z['cfd'] * 100:9.3f} {z['mean'] * 100:9.3f} {2 * z['std'] * 100:8.3f} "
              f"{c['retrained']['zeta']['mean'] * 100:9.3f}  {c['published']['loading']['mae_leading_edge']:.3f} / "
              f"{c['retrained']['loading']['mae_leading_edge']:.3f}")


if __name__ == "__main__":
    main()
