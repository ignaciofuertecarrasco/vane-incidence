<!-- header:start -->
<p align="center">
  <img src="assets/banner.png" alt="vane-incidence" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ignaciofuertecarrasco/vane-incidence/actions/workflows/ci.yml"><img src="https://github.com/ignaciofuertecarrasco/vane-incidence/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/OpenFOAM-17%20%2B%2010%20runs-0b5394" alt="OpenFOAM 17 + 10 runs">
  <img src="https://img.shields.io/badge/CalculiX-FEA-b45309" alt="CalculiX FEA">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-16a34a" alt="license MIT"></a>
</p>

<p align="center">
  <sub>Part of <a href="https://ignaciofuertecarrasco.github.io/cax-portfolio/"><b>One turbine vane, the whole CAX chain</b></a>: twelve small open-source projects around one public turbine benchmark</sub><br>
  <sub><a href="https://github.com/ignaciofuertecarrasco/TurboAI">CFD</a> · <a href="https://github.com/ignaciofuertecarrasco/openfoam-viscous-work">viscous work</a> · <a href="https://github.com/ignaciofuertecarrasco/turboai-surrogates">surrogates</a> · <a href="https://github.com/ignaciofuertecarrasco/turboai-shape-ml">shape ML</a> · <a href="https://github.com/ignaciofuertecarrasco/turboai-damage">damage</a> · <a href="https://github.com/ignaciofuertecarrasco/turboai-agent">agent</a> · <a href="https://github.com/ignaciofuertecarrasco/vane-thermomech">CAD → FEA → CAM</a> · <a href="https://github.com/ignaciofuertecarrasco/cax-components">components</a> · <b>incidence</b> · <a href="https://github.com/ignaciofuertecarrasco/turboai-neural-operator">neural operator</a> · <a href="https://github.com/ignaciofuertecarrasco/turboai-multifidelity">multi-fidelity</a> · <a href="https://github.com/ignaciofuertecarrasco/turboai-agent-eval">agent evaluation</a></sub>
</p>
<!-- header:end -->

**In a real engine the flow does not always reach the first vane row at its design angle: combustor swirl and
off-design operation can shift the inlet angle by up to about ±20°. This project looks at what that does to the
VKI LS-89 vane (loss, leading-edge heat transfer and metal temperature) and at whether a surrogate trained on
±10° can still be trusted at ±20°.**

<!-- glance:start -->
## At a glance

| **< 0.07 pp** | **5.5 mm** | **~10×** | **+18 K** |
|:-:|:-:|:-:|:-:|
| change of the loss between -20° and +20° incidence | movement of the stagnation point along the leading edge | larger leading-edge loading error of a GP used outside its ±10° range | local metal temperature rise on the pressure side at +20° |
<!-- glance:end -->


![Mach number as the inlet angle sweeps from -20° to +20°](results/figures/incidence_sweep.gif)

## What was run

| step | conditions | runs |
|---|---|---|
| aerodynamics | P0 1.6 bar, T0 420 K, exit Mach 0.9, inlet angle -20° to +20° in 5° steps | 9 RANS (TurboAI set-up) |
| heat transfer | engine conditions (10 bar, 1600 K, exit Mach 0.9), -20°, -10°, 0°, +10°, +20° | 5 × (adiabatic + isothermal) |
| metal temperature | baseline cooled vane of vane-thermomech with each hot-gas table | 5 CalculiX thermal / static / modal |
| surrogate | GP of turboai-surrogates (trained on -10° to +10°) against the CFD, then retrained with the ±20° runs | no new runs |

The design inlet angle of the LS-89 is 0° (axial inflow), so the inlet angle here is also the incidence relative to
the design.

## Aerodynamics: the loss hardly moves, the leading edge does

![loss, stagnation point and loading error against the inlet angle](results/figures/aero_sweep.png)

* Between -20° and +20° the loss coefficient changes from 4.82 % to 4.76 %, less than 0.07 points. That is of the
  order of the iterative error of the loss in these runs (about 0.05 points, measured in
  [TurboAI](https://github.com/ignaciofuertecarrasco/TurboAI) by continuing finished runs), so the conclusion is
  that the loss is insensitive to incidence within the numerical uncertainty; the small trend should not be read
  as a result. The LS-89 has a thick, round leading edge and is very tolerant to incidence.
* The stagnation point moves 5.5 mm along the leading edge, from the pressure side at -20° to the suction side
  at +20°.
* The GP trained on ±10° predicts the loss at ±20° within 0.003 points, inside its own 2σ band. Its prediction of the
  wall loading is fine on most of the blade but not at the leading edge: there the error is about ten times larger
  at ±20° than inside the training range, and the predicted Mach number even goes slightly negative. Adding the two
  runs at ±20° to the training set reduces that error by a third to a half.

![blade loading at every inlet angle from -20° to +20°, with a zoom on the leading edge](results/figures/loading_curves.png)

The loading curve does change with incidence, but only on the front of the blade. Positive incidence brings the flow
in more on the pressure side: it accelerates there at once to about Mach 0.15 and accelerates more slowly on the
suction side. Negative incidence does the opposite, with an almost stagnant region just behind the leading edge on the
pressure side. From about mid-chord back, the suction-side peak (Mach ~1.0), the rear diffusion and the trailing edge,
where most of the loss is made, are the same at every angle. That is why the loss hardly moves while the loading, the
stagnation point and the leading-edge heat transfer do.

![loading at ±15° with a zoom on the leading edge](results/figures/loading_extrapolation.png)

So a small global number (the loss) extrapolates well, while a local quantity near the region that changes most (the
leading edge) does not. That is worth keeping in mind before using a surrogate for heat transfer.

## Heat transfer at engine conditions

![leading-edge heat transfer coefficient and adiabatic wall temperature](results/figures/thermal.png)

* The peak heat transfer coefficient at the leading edge stays at 1.7 kW/(m² K) for all angles.
* Positive incidence raises the heat transfer on the front of the pressure side: averaged between 8 and 20 mm from the
  leading edge it goes from 0.73 kW/(m² K) at -20° to 0.97 kW/(m² K) at +20° (+33 %). The suction side changes
  much less (1.93 to 1.82).
* The total heat load into the vane changes by about 2 %.

## Metal temperature of the cooled vane

![metal temperature at design incidence and its change at ±20°](results/figures/metal_temperature.png)

The hot-gas tables go through the vane-thermomech chain (baseline design: seven radial passages, 3 % coolant,
0.3 mm thermal-barrier coating) on its design-sweep mesh:

| inlet angle | -20° | -10° | 0° | +10° | +20° |
|---|---|---|---|---|---|
| leading-edge metal temperature (mid-span, 3 mm band) | 1209 K | 1205 K | 1203 K | 1205 K | 1210 K |
| volume-averaged metal temperature | 1153 K | 1153 K | 1154 K | 1156 K | 1159 K |
| peak metal temperature (trailing edge) | 1570 K | 1570 K | 1569 K | 1570 K | 1570 K |

The effect on the metal is small on average, a few kelvin, but not uniform: at +20° the front of the pressure-side
wall runs up to about 18 K hotter, where the heat transfer coefficient rose. With the usual rule of thumb that creep
life halves for every 10-15 K at these temperatures, a local change of that size is not negligible, even if the loss curve
barely moves. The coating and the conduction through the wall smooth out most of the change in the gas-side heat
transfer.

## Limitations

* One operating point per sweep, 2D RANS on the coarse TurboAI mesh, no transition model: the leading-edge heat
  transfer in particular depends on how the boundary layer is modelled there.
* A uniform inlet angle. Real combustor swirl varies along the span and over the pitch, and comes with temperature
  non-uniformity (hot streaks) that is not included here.
* The FEA uses the baseline cooling design of vane-thermomech; no film cooling.

## Quick start

```bash
pip install -e .        # plus the turboai core package; the FEA step needs vane-thermomech
bash scripts/run.sh python -m vane_incidence.cfd_sweep aero --workers 8        # 9 RANS runs
bash scripts/run.sh python -m vane_incidence.cfd_sweep thermal --alpha 20      # one hot-gas table
python -m vane_incidence.fea --threads 4                                       # vane-thermomech environment
bash scripts/run.sh python -m vane_incidence.extrapolation                     # surrogate against the CFD
bash scripts/run.sh python -m vane_incidence.figures                           # figures (and: figures animation)
```

## Repository layout

```
vane-incidence/
├── vane_incidence/
│   ├── cfd_sweep.py       aerodynamic and heat-transfer runs over the inlet angle
│   ├── fea.py             metal temperature of the cooled vane for each hot-gas table
│   ├── extrapolation.py   GP trained on ±10° against the CFD, and retrained with the ±20° runs
│   └── figures.py         figures and the inlet-angle animation
├── data/                  CFD results (scalars, wall distributions, hot-gas tables)
├── results/               extrapolation metrics, FEA results and figures
├── scripts/run.sh         runs a command with OpenFOAM and the Python environment loaded
└── tests/
```

<!-- footer:start -->
## The series

| # | Project | Question |
|:-:|---|---|
| 1 | [TurboAI](https://github.com/ignaciofuertecarrasco/TurboAI) | OpenFOAM CFD of a transonic vane, checked against the wind tunnel, with a Python API |
| 2 | [openfoam-viscous-work](https://github.com/ignaciofuertecarrasco/openfoam-viscous-work) | Viscous heating in the rhoSimpleFoam energy equation, added as an fvOption |
| 3 | [turboai-surrogates](https://github.com/ignaciofuertecarrasco/turboai-surrogates) | How few CFD runs does a millisecond surrogate need? |
| 4 | [turboai-shape-ml](https://github.com/ignaciofuertecarrasco/turboai-shape-ml) | Gaussian processes or a graph network over blade shape? Design checked by CFD |
| 5 | [turboai-damage](https://github.com/ignaciofuertecarrasco/turboai-damage) | Where does a 0.4 mm defect hurt, and can a model tell without CFD? |
| 6 | [turboai-agent](https://github.com/ignaciofuertecarrasco/turboai-agent) | The toolbox as typed tools for an LLM agent (MCP) |
| 7 | [vane-thermomech](https://github.com/ignaciofuertecarrasco/vane-thermomech) | CAD → mesh → thermal, static and modal FEA of the cooled vane, CAM, ML data set |
| 8 | [cax-components](https://github.com/ignaciofuertecarrasco/cax-components) | CFD, FEA and a differentiable surrogate as Tesseract components |
| 9 | **vane-incidence** (this one) | What ±20° of off-design incidence does to loss, heat transfer and metal temperature |
| 10 | [turboai-neural-operator](https://github.com/ignaciofuertecarrasco/turboai-neural-operator) | Can a neural operator learn the whole flow field from the blade geometry alone? |
| 11 | [turboai-multifidelity](https://github.com/ignaciofuertecarrasco/turboai-multifidelity) | Many coarse-mesh runs and a few fine-mesh runs: how few fine runs are enough? |
| 12 | [turboai-agent-eval](https://github.com/ignaciofuertecarrasco/turboai-agent-eval) | How well do small local LLMs use simulation tools, and what does a harness add? |

Overview page: https://ignaciofuertecarrasco.github.io/cax-portfolio/

## License

MIT, see [LICENSE](LICENSE). The LS-89 geometry and measurements are from T. Arts et al., VKI TN-174 (1990).
<!-- footer:end -->
