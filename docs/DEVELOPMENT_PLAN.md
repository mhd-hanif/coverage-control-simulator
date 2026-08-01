# Development Plan

**Project:** `coverage-control-simulator`
**Status:** draft — living document
**Owner:** Muhammad Hanif (@mhd-hanif)

This document describes where the project is today, where it is going, and the
concrete steps to get there. The goal is to turn the current collection of
Voronoi plotting helpers into a **configurable, open-source multi-robot coverage
control simulator** that researchers and students can pick up, configure, and
extend without reading the internals.

---

## 1. Vision

A user should be able to describe a simulation declaratively — *"12 unicycle
robots, Lloyd coverage, Gaussian-mixture density, 60 seconds"* — and get a
reproducible run, plots, animation, and metrics out of it. Three ways to drive
it:

```bash
# 1. CLI + config file
coverage-sim run configs/lloyd_unicycle.yaml
```

```python
# 2. Python API
from coverage_control import Simulator

sim = Simulator(
    environment="square:0,0,10,10",
    density="gaussian_mixture",
    robots=8,
    kinematics="unicycle",
    partition="voronoi_euclidean",
    controller="lloyd",
)
result = sim.run(t_final=60.0, dt=0.05)
result.animate("output/lloyd_unicycle.gif")
print(result.metrics.summary())
```

```python
# 3. Mix and match — every piece is a swappable object
sim = Simulator(robots=[Unicycle(...), SingleIntegrator(...)], ...)
```

The three axes a user chooses along:

| Axis | Examples |
| --- | --- |
| **Robot kinematics** | single integrator, double integrator, unicycle, differential drive, Dubins car, Ackermann |
| **Number of robots** | any `N`, homogeneous or heterogeneous fleets |
| **Simulation type** | static Voronoi analysis, Lloyd coverage, persistent coverage, one-time (sweep) coverage |

Plus the partition metric (Euclidean, power/weighted, Manhattan, geodesic
around obstacles) and the density function.

---

## 2. Where the project stands today

### What exists

| File | Purpose |
| --- | --- |
| `coverage_control/agents.py` | random position generation; CSV trajectory loading |
| `coverage_control/voronoi.py` | one-line wrapper over `scipy.spatial.Voronoi` |
| `coverage_control/visualization.py` | static Voronoi + density plot |
| `coverage_control/animation.py` | GIF animation of a Voronoi sequence |
| `coverage_control/coverage_density.py` | `CoverageDensity` grid with Gaussian updates |
| `coverage_control/utils.py` | figure saving helper |
| `examples/` | static, dynamic (CSV replay), persistent coverage |
| `tests/` | 3 smoke tests |

### Honest gaps

1. **No control loop.** Nothing in the package computes a control input. The
   "dynamic" and "persistent" examples replay a pre-recorded CSV
   (`input/agents.csv`, 120 timesteps × 5 agents) — the robots are not being
   driven by an algorithm.
2. **No robot model.** Agents are `(N, 2)` position arrays. There is no state,
   no input, no integration step, hence no way to express a unicycle or Dubins
   car.
3. **Unbounded Voronoi cells.** `scipy.spatial.Voronoi` returns infinite
   regions at the hull. Without clipping to a bounded environment, cell
   centroids — the core quantity in Lloyd's algorithm — cannot be computed.
4. **No environment abstraction.** Bounds are inferred from the min/max of the
   trajectory data rather than being a first-class domain.
5. **Density is coupled to visualization.** `CoverageDensity` mixes the grid,
   the update rule, and `plt.show()`. The persistent-coverage update rule lives
   in the example script, not in the package.
6. **No configuration layer.** Every parameter is hard-coded in example
   scripts.
7. **Packaging/infra debt:**
   - `requirements.txt` omits `pandas`, which `agents.py` imports.
   - `setup.py` only; no `pyproject.toml`, no `python_requires`, no extras.
   - `animation.py` requires the external `imagemagick` binary and calls
     `plt.show()` unconditionally — breaks in headless/CI environments.
   - `visualization.py` calls `ax.imshow(...)` twice for the same density
     (once for the plot, once for the colorbar).
   - Tests use the CWD-relative path `input/agents.csv`, so they only pass from
     the repo root.
   - `docs/index.md`, `docs/usage.md`, `CONTRIBUTING.md`, `CHANGELOG.md` are
     empty files.
   - No CI, no linting, no coverage reporting.

None of this is wasted work — the plotting and density code is the right
starting point. The plan below keeps it and builds the missing spine around it.

---

## 3. Target architecture

```
coverage_control/
├── core/
│   ├── simulator.py        # the run loop: step, record, terminate
│   ├── state.py            # RobotState, FleetState, SimulationResult
│   └── registry.py         # name -> class lookup for config-driven creation
├── environment/
│   ├── domain.py           # rectangular / polygonal bounded region
│   ├── obstacles.py        # (later) obstacle set
│   └── grid.py             # discretization shared by density + metrics
├── density/
│   ├── base.py             # DensityFunction interface: phi(q), phi(q, t)
│   ├── uniform.py
│   ├── gaussian_mixture.py
│   ├── from_image.py       # load a PNG/array as an importance map
│   └── time_varying.py
├── kinematics/
│   ├── base.py             # RobotModel: state_dim, input_dim, f(x, u), limits
│   ├── single_integrator.py
│   ├── double_integrator.py
│   ├── unicycle.py
│   ├── differential_drive.py
│   ├── dubins.py
│   └── ackermann.py
├── partition/
│   ├── base.py             # Partition interface: regions, centroids, masses
│   ├── voronoi_euclidean.py
│   ├── voronoi_power.py    # weighted / heterogeneous sensing radii
│   ├── voronoi_manhattan.py
│   ├── voronoi_geodesic.py # obstacle-aware
│   └── clipping.py         # bound scipy cells to the domain polygon
├── control/
│   ├── base.py             # Controller: compute(fleet_state, partition, t) -> U
│   ├── lloyd.py            # classic Lloyd / Cortes et al.
│   ├── lloyd_time_varying.py
│   ├── persistent.py       # persistent coverage
│   ├── one_time.py         # one-time / sweep coverage
│   └── trackers/           # maps a velocity command onto nonholonomic models
├── metrics/
│   ├── coverage_cost.py    # H(p) = ∫ f(||q - p_i||) phi(q) dq
│   ├── centroid_error.py
│   └── recorder.py
├── io/
│   ├── config.py           # YAML/dict -> Simulator (validated)
│   ├── csv_io.py           # existing loader, generalized to full state
│   └── cli.py              # `coverage-sim run|list|validate`
└── viz/
    ├── static.py           # today's visualization.py
    ├── animate.py          # today's animation.py, backend-agnostic
    └── style.py
```

**Design rules:**

- Every extension point is an abstract base class + a registry entry, so adding
  a kinematic model or a controller means adding one file, not editing the
  simulator.
- The simulator core never imports matplotlib. Visualization consumes a
  `SimulationResult`.
- Everything is seedable and reproducible: a config file plus a seed fully
  determines a run.
- Backward compatibility: the current top-level functions
  (`generate_agents`, `compute_voronoi`, `plot_voronoi`, `animate_voronoi`)
  stay importable as thin shims through at least v1.0, with deprecation
  warnings from v0.5.

### The key interfaces

```python
class RobotModel(ABC):
    state_dim: int
    input_dim: int

    @abstractmethod
    def dynamics(self, x: np.ndarray, u: np.ndarray) -> np.ndarray: ...

    @abstractmethod
    def position(self, x: np.ndarray) -> np.ndarray:   # -> (2,) for partitioning
        ...

    def clip_input(self, u: np.ndarray) -> np.ndarray: ...


class Partition(ABC):
    @abstractmethod
    def compute(self, positions, domain, density) -> "PartitionResult": ...
    # PartitionResult: cell polygons, centroids, masses, neighbor graph


class Controller(ABC):
    @abstractmethod
    def compute(self, fleet_state, partition_result, t) -> np.ndarray: ...
```

Nonholonomic models are handled by a **velocity-tracking layer**: coverage
controllers emit a desired velocity in the plane; a per-model tracker converts
it to the model's actual inputs (e.g. `(v, ω)` for a unicycle via a feedback
linearization about an offset point, or a steering law for Dubins). This keeps
controllers independent of kinematics — the combinatorial explosion of
"controller × model" implementations never happens.

---

## 4. Roadmap

### v0.2 — Foundations *(no new features, all groundwork)*

- [ ] Add `pyproject.toml`; keep `setup.py` as a shim. Declare `pandas`,
      `requires-python = ">=3.10"`, extras `[dev]`, `[docs]`, `[geometry]`.
- [ ] Fix `requirements.txt` (add `pandas`).
- [ ] Make tests path-independent (`pathlib` fixtures, `tests/data/`).
- [ ] Remove the double `imshow` in `visualization.py`.
- [ ] Make `animate_voronoi` headless-safe: `show=False` default, prefer the
      `pillow` writer, fall back to `ffmpeg`/`imagemagick`.
- [ ] GitHub Actions CI: pytest on Python 3.10–3.13, plus `ruff`, `mypy` and
      a coverage floor (advisory until the debt above is paid down).
- [ ] Fill `CONTRIBUTING.md`, `CHANGELOG.md` (Keep a Changelog format),
      add `CODE_OF_CONDUCT.md`, issue/PR templates.

### v0.3 — Environment, density, and bounded Voronoi

- [ ] `Domain` (rectangle + convex polygon) with `contains`, `sample`, `area`.
- [ ] Voronoi cell clipping to the domain — the single most important missing
      piece. Half-plane intersection (Sutherland–Hodgman) against the domain
      polygon; `shapely` as an optional accelerator, pure-numpy fallback.
- [ ] `PartitionResult` with polygon vertices, area, centroid, and mass.
- [ ] `DensityFunction` interface + `Uniform`, `GaussianMixture`, `FromImage`.
- [ ] Refactor `CoverageDensity` into `environment/grid.py` (grid only) +
      `density/` (update rules), with the plotting split out.
- [ ] Numerical integration of `∫_V q·φ(q) dq` over cells: grid quadrature
      first, exact polygon centroid for the uniform case.
- [ ] **Deliverable:** static Voronoi analysis with a bounded domain and a
      chosen metric — first user-facing simulation type.

### v0.4 — Robot models and the simulation loop

- [ ] `RobotModel` base + single integrator, double integrator, unicycle,
      differential drive, Dubins.
- [ ] Integrators: explicit Euler and RK4.
- [ ] Input saturation and per-model limits (`v_max`, `ω_max`, turn radius).
- [ ] `Simulator` loop: init → partition → control → integrate → record.
- [ ] `SimulationResult`: full state history, timestamps, metrics, replay-able.
- [ ] Heterogeneous fleets (mixed models in one run).
- [ ] Velocity trackers mapping planar velocity commands to each model.

### v0.5 — Coverage controllers

- [ ] **Lloyd's algorithm** (Cortés et al. gradient descent to centroids) — the
      reference implementation, must reproduce the textbook result.
- [ ] **Time-varying-density Lloyd (TVD-C)** for moving importance regions.
- [ ] **Persistent coverage**: promote the example's decay/recovery rule into
      `control/persistent.py` with a proper accumulated-coverage field.
- [ ] **One-time / sweep coverage**: terminate when every cell has been visited
      to a threshold; report time-to-completion.
- [ ] Metrics: coverage cost `H(p)`, centroid error, density residual,
      per-robot travel distance, time-to-convergence.
- [ ] Deprecation shims for the v0.1 public functions.

### v0.6 — Configuration and CLI

- [ ] YAML schema + validation (pydantic or a hand-rolled validator).
- [ ] Registry-driven instantiation: `kinematics: unicycle` resolves by name.
- [ ] `coverage-sim run|validate|list` CLI entry point.
- [ ] `configs/` with a worked example per simulation type.
- [ ] Deterministic seeding across numpy and all samplers.
- [ ] Batch/sweep mode: run a parameter grid, aggregate metrics to CSV.

Target config format:

```yaml
name: lloyd_unicycle_12
seed: 42

environment:
  type: rectangle
  bounds: [0.0, 0.0, 10.0, 10.0]

density:
  type: gaussian_mixture
  components:
    - {mean: [3.0, 3.0], sigma: 1.0, weight: 1.0}
    - {mean: [7.5, 6.0], sigma: 1.5, weight: 0.6}

robots:
  count: 12
  kinematics: unicycle          # single_integrator | unicycle | dubins | ...
  limits: {v_max: 1.0, omega_max: 2.0}
  initial: {mode: random_uniform}

partition:
  type: voronoi
  metric: euclidean             # euclidean | manhattan | power | geodesic

simulation:
  type: lloyd                   # static | lloyd | persistent | one_time
  t_final: 60.0
  dt: 0.05
  integrator: rk4

output:
  dir: output/lloyd_unicycle_12
  animate: true
  format: gif
  metrics: true
```

### v0.7 — Visualization and documentation

- [ ] Rework `viz/` around `SimulationResult`; consistent styling, colored
      cells, centroid markers, trajectory trails, density underlay.
- [ ] Live-preview mode (draw while simulating) and offline export.
- [ ] Metric plots: cost vs. time, centroid error vs. time.
- [ ] MkDocs Material site published to GitHub Pages: quickstart, concepts,
      per-model and per-controller pages, API reference, "add your own
      controller/kinematics" guides.
- [ ] Jupyter notebook tutorials; Binder/Colab links.
- [ ] Fill the currently empty `docs/index.md` and `docs/usage.md`.

### v1.0 — Public release

- [ ] Published on PyPI; `pip install coverage-control-simulator`.
- [ ] ≥ 85% test coverage; validation tests against published results.
- [ ] Benchmark suite (`N` = 5/20/100) with timing recorded in CI.
- [ ] Stable, documented, semver-guaranteed public API.
- [ ] `CITATION.cff` + Zenodo DOI.
- [ ] Announcement, screenshots/GIF gallery in the README.

### Beyond v1.0

- ROS 2 Humble bridge (already promised in the README): publish the fleet over
  topics, run the same controllers against Gazebo or real hardware.
- Obstacles and geodesic (non-convex) partitions.
- Communication constraints: limited range, delays, packet loss, and
  *distributed* controller variants where each robot only sees its neighbors.
- Coverage under uncertainty; learning-based density estimation.
- 3D coverage and aerial robots.
- Multi-scale / heterogeneous sensing footprints (power diagrams already give
  the geometric basis).

---

## 5. Milestone ordering rationale

The dependency chain is strict and worth stating plainly:

```
bounded Voronoi cells  →  cell centroids  →  Lloyd's algorithm
robot models + loop    →  nonholonomic robots doing coverage
config layer           →  "specify your simulation" UX
```

Cell clipping (v0.3) is the true blocker. Everything advertised as the headline
feature — Lloyd, persistent, one-time coverage — reduces to computing centroids
of density-weighted bounded cells. It gets built first and gets the most tests.

---

## 6. Testing strategy

| Layer | What to test |
| --- | --- |
| Geometry | clipped cells tile the domain; areas sum to domain area; centroids match analytic values for symmetric configurations |
| Kinematics | integrating zero input holds state; unicycle traces a circle under constant `(v, ω)`; Dubins respects minimum turn radius; limits are honored |
| Partition | Euclidean cells match `scipy` on interior points; power diagram reduces to Voronoi with equal weights |
| Controllers | Lloyd is monotonically non-increasing in `H(p)`; converges to a centroidal Voronoi configuration; uniform density + square domain reproduces the known CVT |
| Simulator | reproducibility under a fixed seed; RK4 more accurate than Euler on an analytic case |
| Config | invalid configs fail loudly with useful messages; every `configs/*.yaml` loads and runs a few steps |
| Regression | golden metrics for the example configs, tolerance-checked |

CI runs the fast suite on every PR; the slow suite (full-length runs,
animation export) runs nightly.

---

## 7. Open-source readiness checklist

- [x] MIT license
- [ ] `CONTRIBUTING.md` — dev setup, style, test, PR flow
- [ ] `CODE_OF_CONDUCT.md` — Contributor Covenant
- [ ] Issue and PR templates; `good first issue` labels
- [ ] CI badges, coverage badge, PyPI badge in the README
- [ ] README rewrite: what it is, one GIF, 30-second quickstart, capability
      matrix, link to docs
- [ ] Semantic versioning + maintained `CHANGELOG.md`
- [ ] Documentation site on GitHub Pages
- [ ] `CITATION.cff` so academic users can cite it
- [ ] Roadmap issues mirroring this document, so contributors can self-serve

**Good first issues to seed:** add a kinematic model; add a density function;
add a colormap/style preset; improve a docstring; add a config example; write a
tutorial notebook.

---

## 8. References to implement against

- Cortés, Martínez, Karatas, Bullo — *Coverage Control for Mobile Sensing
  Networks* (IEEE T-RA, 2004). The Lloyd baseline.
- Lloyd — *Least Squares Quantization in PCM* (1982).
- Du, Faber, Gunzburger — *Centroidal Voronoi Tessellations* (SIAM Review,
  1999). Quadrature and convergence.
- Lee, Diaz-Mercado, Egerstedt — *Multirobot Control Using Time-Varying Density
  Functions* (IEEE T-RO, 2015). TVD-C.
- Smith, Schwager, Rus — *Persistent Robotic Tasks* (IEEE T-RO, 2012).
- Bullo, Cortés, Martínez — *Distributed Control of Robotic Networks* (2009).
  Distributed variants and communication constraints.

---

## 9. How to use this document

This is a living plan, not a contract. Each unchecked box should become a
GitHub issue as it is picked up; each completed milestone should be tagged and
recorded in `CHANGELOG.md`. Proposals to reorder, add, or drop items are
welcome — open an issue referencing the relevant section.
