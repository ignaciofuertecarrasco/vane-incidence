"""Figures and the inlet-angle animation.

    bash scripts/run.sh python -m vane_incidence.figures            # all figures that the data allow
    bash scripts/run.sh python -m vane_incidence.figures animation  # MP4 of the Mach field over the sweep
"""
from __future__ import annotations

import json
import sys

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from vane_incidence import DATA, RESULTS  # noqa: E402
from vane_incidence.cfd_sweep import AERO_ANGLES, THERMAL_ANGLES, stagnation  # noqa: E402

FIG = RESULTS / "figures"


def _wall(d):
    return np.genfromtxt(d / "wall.csv", delimiter=",", names=True)


def aero_sweep():
    ex = json.loads((RESULTS / "extrapolation.json").read_text())
    cases = ex["cases"]
    a = np.array([c["alpha"] for c in cases])
    fig, ax = plt.subplots(1, 3, figsize=(15, 5.4))

    z_cfd = np.array([c["published"]["zeta"]["cfd"] for c in cases]) * 100
    for tag, col, lab in (("published", "C0", "GP trained on ±10°"), ("retrained", "C2", "GP + runs at ±20°")):
        m = np.array([c[tag]["zeta"]["mean"] for c in cases]) * 100
        s = np.array([c[tag]["zeta"]["std"] for c in cases]) * 100
        ax[0].plot(a, m, "-", c=col, lw=1.6, label=lab)
        ax[0].fill_between(a, m - 2 * s, m + 2 * s, color=col, alpha=0.15, lw=0)
    ax[0].plot(a, z_cfd, "ko", ms=5, label="CFD")
    added = [c["alpha"] for c in cases if c["added"]]
    ax[0].plot(added, [z_cfd[list(a).index(v)] for v in added], "o", mfc="none", mec="C2", ms=10, mew=1.5,
               label="runs added to the training set")
    ax[0].set_ylabel("loss coefficient ζ [%]")
    ax[0].set_title("Loss changes by less than 0.07 points", fontsize=10)

    s_stag = []
    for v in a:
        w = _wall(DATA / "aero" / f"a{v:+03d}")
        s_stag.append(stagnation(w["s"], w["p"]) * 1e3)
    ax[1].plot(a, s_stag, "ko-", ms=4)
    ax[1].axhline(0, c="0.5", lw=0.8)
    ax[1].set_ylabel("stagnation point s [mm] (> 0: suction side)")
    ax[1].set_title("The stagnation point moves along the leading edge", fontsize=10)

    for tag, col, lab in (("published", "C0", "GP trained on ±10°"), ("retrained", "C2", "GP + runs at ±20°")):
        le = np.array([c[tag]["loading"]["mae_leading_edge"] for c in cases])
        rest = np.array([c[tag]["loading"]["mae_rest"] for c in cases])
        ax[2].plot(a, le, "-o", c=col, ms=4, label=f"{lab}, x/c < 0.1")
        ax[2].plot(a, rest, "--", c=col, lw=1.2, label=f"{lab}, rest of the blade")
    ax[2].set_ylabel("mean error of the wall Mach number")
    ax[2].set_title("Loading: the error concentrates at the leading edge", fontsize=10)

    for x in ax:
        x.axvspan(-10, 10, color="0.85", alpha=0.6, lw=0, zorder=0)
        x.set_xlabel("inlet flow angle [deg]  (grey: training range)")
        x.grid(alpha=0.3)
    ax[0].legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
    ax[2].legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
    fig.tight_layout()
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "aero_sweep.png", dpi=150)
    plt.close(fig)


def loading_extrapolation(angles=(-15, 15)):
    ex = json.loads((RESULTS / "extrapolation.json").read_text())
    xs = np.array(ex["x_stations"])
    n = len(xs)
    cases = {c["alpha"]: c for c in ex["cases"]}
    fig, ax = plt.subplots(1, len(angles), figsize=(11, 4.4), sharey=True)
    for x, al in zip(ax, angles):
        c = cases[al]
        cfd = np.array(c["cfd_mis_curve"])
        for tag, sty, lab in (("published", "--", "GP trained on ±10°"), ("retrained", ":", "GP + runs at ±20°")):
            p = np.array(c[tag]["mis_curve"])
            x.plot(xs, p[:n], sty, c="C0", lw=1.6, label=lab)
            x.plot(xs, p[n:], sty, c="C3", lw=1.6)
        x.plot(xs, cfd[:n], "C0", lw=2, label="CFD, suction side")
        x.plot(xs, cfd[n:], "C3", lw=2, label="CFD, pressure side")
        x.axhline(0, c="k", lw=0.6)
        ins = x.inset_axes([0.41, 0.37, 0.28, 0.32])         # zoom on the leading edge
        le = xs <= 0.1
        for tag, sty in (("published", "--"), ("retrained", ":")):
            p = np.array(c[tag]["mis_curve"])
            ins.plot(xs[le], p[:n][le], sty, c="C0", lw=1.4)
            ins.plot(xs[le], p[n:][le], sty, c="C3", lw=1.4)
        ins.plot(xs[le], cfd[:n][le], "C0", lw=1.8)
        ins.plot(xs[le], cfd[n:][le], "C3", lw=1.8)
        ins.axhline(0, c="k", lw=0.5)
        ins.set_title("leading edge, x/c < 0.1", fontsize=8)
        ins.tick_params(labelsize=7)
        ins.grid(alpha=0.3)
        x.set_title(f"inlet angle {al:+d}° (not in the training data)", fontsize=10)
        x.set_xlabel("x / c_ax")
        x.grid(alpha=0.3)
    ax[0].set_ylabel("isentropic Mach number")
    ax[0].legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG / "loading_extrapolation.png", dpi=150)
    plt.close(fig)


def _angle_colours(angles):
    """Design angle black; negative angles in blues and positive in reds, darker with the magnitude."""
    from matplotlib.colors import BoundaryNorm, ListedColormap
    top = max(abs(a) for a in angles)
    cols = []
    for a in angles:
        if a == 0:
            cols.append("#111111")
        else:
            cmap = plt.get_cmap("Blues" if a < 0 else "Reds")
            cols.append(cmap(0.35 + 0.6 * abs(a) / top))
    step = angles[1] - angles[0]
    edges = [a - step / 2 for a in angles] + [angles[-1] + step / 2]
    return cols, ListedColormap(cols), BoundaryNorm(edges, len(angles))


def loading_curves():
    """Blade loading at every inlet angle of the sweep: what changes and where."""
    angles = sorted(AERO_ANGLES)
    cols, cmap, norm = _angle_colours(angles)
    fig, ax = plt.subplots(1, 2, figsize=(12.6, 4.9), gridspec_kw=dict(width_ratios=[1.45, 1]))
    zoom = 0.2
    for a, col in zip(angles, cols):
        w = _wall(DATA / "aero" / f"a{a:+03d}")
        xn = (w["x"] - w["x"].min()) / np.ptp(w["x"])
        lw, z = (2.2, 5) if a == 0 else (1.3, 3)
        for flag, ls in ((1, "-"), (0, "--")):
            k = w["is_suction"] == flag
            o = np.argsort(xn[k])
            for x in ax:
                x.plot(xn[k][o], w["Mis"][k][o], ls, c=col, lw=lw, zorder=z)
    ax[0].axvspan(0, zoom, color="0.9", lw=0, zorder=0)
    ax[0].text(zoom / 2, 1.13, "zoom →", ha="center", fontsize=8.5, color="0.35")
    ax[0].annotate("rear half: the same curve\nat every angle",
                   xy=(0.75, 0.97), xytext=(0.5, 0.58), fontsize=8.5, color="0.25",
                   arrowprops=dict(arrowstyle="->", color="0.45", lw=0.9))
    ax[0].plot([], [], "-", c="0.3", label="suction side")
    ax[0].plot([], [], "--", c="0.3", label="pressure side")
    ax[0].legend(frameon=False, loc="lower right", bbox_to_anchor=(0.86, 0.0), fontsize=9)
    ax[0].set(xlim=(0, 1), ylim=(-0.02, 1.2), xlabel="x / c_ax", ylabel="isentropic Mach number",
              title="Blade loading from -20° to +20° of incidence")
    ax[1].set(xlim=(0, zoom), ylim=(-0.02, 0.55), xlabel="x / c_ax",
              title="Leading edge: where the incidence acts")
    ax[1].set_xticks([0, 0.05, 0.1, 0.15, 0.2])
    for x in ax:
        x.axhline(0, c="k", lw=0.5)
        x.grid(alpha=0.3)
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    cb = fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.015, ticks=angles)
    cb.set_label("inlet flow angle relative to design [deg]")
    cb.ax.set_yticklabels([f"{a:+d}" if a else "0 (design)" for a in angles])
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "loading_curves.png", dpi=170, bbox_inches="tight")
    plt.close(fig)


def thermal():
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.4))
    cmap = plt.get_cmap("coolwarm")
    for al in THERMAL_ANGLES:
        d = DATA / "thermal" / f"a{al:+03d}"
        if not (d / "hot_gas.csv").exists():
            continue
        t = np.genfromtxt(d / "hot_gas.csv", delimiter=",", names=True)
        o = np.argsort(t["s"])
        s, near = t["s"][o] * 1e3, np.abs(t["s"][o]) < 0.02
        col = cmap((al + 20) / 40)
        ax[0].plot(s[near], t["h"][o][near] / 1e3, c=col, lw=1.6, label=f"{al:+d}°")
        ax[1].plot(s[near], t["T_aw"][o][near], c=col, lw=1.6, label=f"{al:+d}°")
    ax[0].set_ylabel("heat transfer coefficient h [kW/(m² K)]")
    ax[1].set_ylabel("adiabatic wall temperature [K]")
    for x in ax:
        x.set_xlabel("surface distance s [mm]  (pressure side < 0 < suction side)")
        x.grid(alpha=0.3)
    ax[0].legend(frameon=False, fontsize=8, title="inlet angle", title_fontsize=8)
    ax[0].set_title("Leading-edge heat transfer at engine conditions (10 bar, 1600 K)", fontsize=10)
    ax[1].set_title("Adiabatic wall temperature near the leading edge", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "thermal.png", dpi=150)
    plt.close(fig)


def metal():
    from scipy.interpolate import griddata

    rows = []
    for al in THERMAL_ANGLES:
        f = RESULTS / "fea" / f"a{al:+03d}" / "qois.json"
        if f.exists():
            rows.append(json.loads(f.read_text()))
    if len(rows) < len(THERMAL_ANGLES):
        return
    sec = {al: np.load(RESULTS / "fea" / f"a{al:+03d}" / "midspan.npz") for al in (-20, 0, 20)}
    ref = sec[0]
    x, y = ref["xy"][:, 0] * 1e3, ref["xy"][:, 1] * 1e3

    def holes(ax):
        for (hx, hy), d in zip(ref["hole_xy"] * 1e3, ref["hole_d"]):
            ax.add_patch(plt.Circle((hx, hy), d * 500, fc="w", ec="none"))
        ax.set_aspect("equal")
        ax.set_xticks([]), ax.set_yticks([])

    fig = plt.figure(figsize=(15, 5.2))
    ax = fig.add_axes([0.02, 0.1, 0.16, 0.78])
    tc = ax.tricontourf(x, y, ref["T"], levels=30, cmap="inferno")
    holes(ax)
    ax.set_title("design incidence (0°)", fontsize=10)
    cb = fig.colorbar(tc, ax=ax, fraction=0.08, pad=0.03)
    cb.set_label("metal temperature at mid-span [K]", fontsize=9)
    cb.ax.tick_params(labelsize=8)

    lim = 0
    deltas = {}
    for al in (-20, 20):
        d = sec[al]
        Ti = griddata(d["xy"], d["T"], ref["xy"], method="linear")
        deltas[al] = Ti - ref["T"]
        lim = max(lim, np.nanmax(np.abs(deltas[al])))
    lim = 2 * np.ceil(lim / 2)
    for k, al in enumerate((-20, 20)):
        ax = fig.add_axes([0.25 + k * 0.17, 0.1, 0.13, 0.78])
        m = np.isfinite(deltas[al])
        tc = ax.tricontourf(x[m], y[m], deltas[al][m], levels=np.linspace(-lim, lim, 25), cmap="RdBu_r")
        holes(ax)
        ax.set_title(f"{al:+d}° minus 0°", fontsize=10)
    cax = fig.add_axes([0.555, 0.1, 0.008, 0.78])
    cb = fig.colorbar(tc, cax=cax, ticks=np.arange(-lim, lim + 1, 4))
    cb.set_label("temperature change [K]", fontsize=9)
    cb.ax.tick_params(labelsize=8)

    ax = fig.add_axes([0.69, 0.14, 0.29, 0.74])
    a = [r["alpha_in_deg"] for r in rows]
    ax.plot(a, [r["T_leading_edge"] for r in rows], "o-", c="C3", label="leading edge (mid-span, 3 mm band)")
    ax.plot(a, [r["T_mean"] for r in rows], "s-", c="C0", label="volume average")
    ax.set_xlabel("inlet flow angle [deg]")
    ax.set_ylabel("metal temperature [K]")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=8, loc="center right")
    ax.set_title("Leading-edge and mean metal temperature", fontsize=10)
    fig.savefig(FIG / "metal_temperature.png", dpi=150)
    plt.close(fig)


def animation(fps=2):
    import imageio_ffmpeg
    from matplotlib import animation as anim
    from turboai.config import PITCH, PROFILE, RUNS

    plt.rcParams["animation.ffmpeg_path"] = imageio_ffmpeg.get_ffmpeg_exe()

    blade = np.loadtxt(PROFILE) * 1e3
    frames = []
    for al in AERO_ANGLES:
        f = RUNS / "incidence" / f"a{al:+03d}" / "results" / "fields.npz"
        if f.exists():
            d = np.load(f)
            xy, M = d["xy"] * 1e3, d["Mach"]
            # periodic copies of the passage above and below, so that the view has no empty corners
            shifts = (-1, 0, 1)
            xy = np.vstack([xy + [0.0, k * PITCH * 1e3] for k in shifts])
            frames.append((al, xy, np.tile(M, len(shifts))))
    if not frames:
        return
    seq = frames + frames[-2:0:-1]                      # there and back again
    fig, ax = plt.subplots(figsize=(7.2, 7.2), dpi=150)
    fig.subplots_adjust(0.02, 0.06, 0.98, 0.9)

    def draw(i):
        ax.clear()
        al, xy, M = seq[i]
        ax.tricontourf(xy[:, 0], xy[:, 1], M, levels=np.linspace(0, 1.3, 40), cmap="turbo", extend="max")
        for k in (-1, 0, 1):
            ax.fill(blade[:, 0], blade[:, 1] + k * PITCH * 1e3, c="0.25")
        ax.annotate("", xy=(-4, 2), xytext=(-4 - 14 * np.cos(np.radians(al)), 2 - 14 * np.sin(np.radians(al))),
                    arrowprops=dict(arrowstyle="-|>", color="w", lw=2.5))
        ax.set_aspect("equal")
        ax.set_xlim(-22, 42)
        ax.set_ylim(-14, 50)
        ax.axis("off")
        ax.set_title(f"inlet flow angle {al:+d}°   (Mach number, LS-89, exit Mach 0.9)", fontsize=11)

    a = anim.FuncAnimation(fig, draw, frames=len(seq))
    FIG.mkdir(parents=True, exist_ok=True)
    a.save(FIG / "incidence_sweep.mp4", writer=anim.FFMpegWriter(fps=fps, bitrate=2500))
    a.save(FIG / "incidence_sweep.gif", writer=anim.PillowWriter(fps=fps), dpi=70)   # for the README
    plt.close(fig)


if __name__ == "__main__":
    wanted = set(sys.argv[1:])
    for fn in (aero_sweep, loading_curves, loading_extrapolation, thermal, metal, animation):
        if (not wanted and fn is not animation) or fn.__name__ in wanted:
            fn()
            print("done:", fn.__name__)
