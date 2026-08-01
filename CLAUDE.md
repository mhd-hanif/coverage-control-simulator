# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this project is

`coverage-control-simulator` is an **open-source Python package for simulating
and testing multi-robot coverage control scenarios**. It is aimed at robotics
researchers, students, and software developers who need to prototype and
compare coverage algorithms without wiring up a full robotics stack.

The domain concepts it implements:

- **Voronoi partitions** — dividing an environment into cells, one per robot,
  under a chosen metric (Euclidean, power/weighted, Manhattan, geodesic).
- **Lloyd's algorithm** — gradient descent toward density-weighted cell
  centroids, the reference coverage controller.
- **Persistent coverage** — repeatedly revisiting regions whose coverage decays
  over time.
- **One-time / sweep coverage** — cover every point once, then terminate.
- **Robot kinematics** — single integrator, double integrator, unicycle,
  differential drive, Dubins car, Ackermann.

Users configure a simulation declaratively (robot model, robot count,
simulation type, density function, partition metric) and get back trajectories,
metrics, plots, and animations.

**Read `docs/DEVELOPMENT_PLAN.md` before starting non-trivial work.** It records
the current state, the known gaps, the target architecture, and the versioned
roadmap. Keep it up to date as milestones land.

## Your role here

Act as a robotics software developer contributing to an open-source package.
That means:

- **Correctness of the math matters more than speed of delivery.** This is a
  simulator others will trust for research results. A subtly wrong centroid
  integral is worse than no feature.
- **Public API is a promise.** Anything exported from `coverage_control` is
  something a user may depend on. Design it deliberately; deprecate rather than
  break.
- **Every feature ships with tests and documentation.** Not as a follow-up.
- **Prefer clarity over cleverness.** Readers include students learning the
  algorithms from this code.

---

## Coding standards

### Style — PEP 8, enforced by Ruff

- Follow **PEP 8**. Do not hand-argue formatting: `ruff format` is the
  authority.
- Line length **88**.
- **Ruff** replaces flake8 + isort + black + pyupgrade. One tool, configured in
  `pyproject.toml`.

```bash
ruff format .        # format
ruff check . --fix   # lint and autofix
```

### Type hints — PEP 484 / PEP 585, checked by mypy

- Annotate all public functions, methods, and class attributes.
- Use built-in generics (`list[float]`, `dict[str, Any]`), not `typing.List`.
- Use `X | None`, not `Optional[X]` — the floor is Python 3.10.
- Use `numpy.typing.NDArray[np.float64]` for arrays.
- `mypy` runs in strict-ish mode on `coverage_control/`; tests are exempt.

```bash
mypy coverage_control
```

### Docstrings — PEP 257, NumPy style

NumPy style is the convention in the scientific Python ecosystem (numpy, scipy,
matplotlib), it is what this repo already uses, and `mkdocstrings` renders it
into the API reference automatically. Every public module, class, and function
gets one.

```python
def compute_centroid(
    cell: NDArray[np.float64],
    density: DensityFunction,
    resolution: float = 0.01,
) -> NDArray[np.float64]:
    """Compute the density-weighted centroid of a Voronoi cell.

    Parameters
    ----------
    cell : ndarray of shape (M, 2)
        Vertices of the (bounded, counter-clockwise) cell polygon.
    density : DensityFunction
        Importance density phi(q) evaluated over the cell.
    resolution : float, default=0.01
        Grid spacing used for numerical quadrature.

    Returns
    -------
    ndarray of shape (2,)
        Centroid coordinates.

    Raises
    ------
    DegenerateCellError
        If the cell has zero area or zero density mass.

    Notes
    -----
    Evaluates ``C = (∫ q phi(q) dq) / (∫ phi(q) dq)`` by grid quadrature.

    References
    ----------
    .. [1] Cortés et al., "Coverage Control for Mobile Sensing Networks",
           IEEE T-RA, 2004.

    Examples
    --------
    >>> compute_centroid(unit_square, Uniform())
    array([0.5, 0.5])
    """
```

Rules specific to this codebase:

- **Always document array shapes** — `(N, 2)`, `(T, N, 2)`, `(2,)`. Shape bugs
  are the most common failure mode here.
- **Document units and frames** — metres, radians, world frame vs. body frame.
- **Cite the paper** for any implemented algorithm, in a `References` section.

### Design — SOLID

The target architecture in `docs/DEVELOPMENT_PLAN.md` §3 is a direct
application of these. What each one means *here*, concretely:

**S — Single responsibility.** One module, one job. The current
`CoverageDensity` class is the counter-example to fix: it owns the grid, the
update rule, *and* the plotting. That is three responsibilities and it is why
the persistent-coverage update rule ended up stranded in an example script.
Grid geometry, density evaluation, and rendering are separate modules.

**O — Open/closed.** Adding a kinematic model, a controller, a density
function, or a partition metric must mean **adding one file and one registry
entry — never editing `Simulator`**. If a new robot model forces a change to
the simulation loop, the abstraction is wrong. This is the single most
important principle for this project, because "users can specify their own
model/algorithm" is the whole product.

**L — Liskov substitution.** Any `RobotModel` must work anywhere any other
does: a Dubins car must drop into a simulation written for a single
integrator. Practical consequence: **no `isinstance` checks on models or
controllers in the core loop.** If a controller needs to know it is driving a
unicycle, the design has leaked — that is exactly what the velocity-tracker
layer exists to prevent.

**I — Interface segregation.** Keep the ABCs narrow. A `Partition` must
provide cells, centroids, and masses; only some need a neighbour graph, so
that belongs in a separate optional protocol rather than as a method every
implementation is forced to stub out. Better two small interfaces than one
with `raise NotImplementedError` in half its methods.

**D — Dependency inversion.** `Simulator` depends on the abstractions
(`RobotModel`, `Partition`, `Controller`, `DensityFunction`), never on
concrete classes. Concretes are resolved by the registry from config and
injected in. This is also what makes the code testable — a fake controller in
a unit test is just another implementation.

Apply these with judgement, not as ceremony. Do not add an interface for
something with exactly one implementation and no prospect of a second; the
extension points listed above earn their abstraction because users are
expected to plug into them.

### Naming

- `snake_case` for functions/variables, `PascalCase` for classes,
  `UPPER_SNAKE` for constants, leading `_` for private.
- Math-faithful short names are acceptable **inside** an algorithm where they
  mirror the cited paper (`phi`, `q`, `p_i`, `H`) — but the docstring must map
  them to meaning. Public API names are always descriptive.

---

## Testing

**pytest**, with **pytest-cov** for coverage.

```bash
pytest                              # full suite
pytest --cov=coverage_control --cov-report=term-missing
pytest -m "not slow"                # fast suite (what CI runs per PR)
```

### Coverage targets

| Scope | Minimum |
| --- | --- |
| `coverage_control/` overall | **85%** — CI fails below this |
| `coverage_control/core/`, `partition/`, `control/`, `kinematics/` | **90%** |
| `viz/` | best effort — plotting is hard to assert on |

Coverage is a floor, not a goal. A test that executes a line without asserting
anything about it is worse than no test, because it buys coverage while hiding
a gap.

### What to test

- **Invariants over examples** where possible. Clipped Voronoi cells must tile
  the domain and their areas must sum to the domain area — that catches more
  bugs than any single hand-checked case. Use **hypothesis** for property-based
  tests on geometry.
- **Analytic ground truth.** A unicycle under constant `(v, ω)` traces a circle
  of radius `v/ω`. Uniform density on a square converges to a known CVT. Assert
  against the closed form, not against a recorded output.
- **Algorithm guarantees.** Lloyd's cost `H(p)` must be monotonically
  non-increasing. Assert the property the paper proves.
- **Reproducibility.** Same seed, same config → bit-identical trajectories.
- **Regression.** Golden metrics for each `configs/*.yaml`, tolerance-checked.

### Conventions

- Tests mirror the package layout: `tests/partition/test_clipping.py`.
- Name them for the behaviour: `test_clipped_cells_tile_the_domain`, not
  `test_clip_2`.
- Use `tmp_path` and `pathlib`; **never** CWD-relative paths — tests must pass
  from any directory.
- Shared fixtures in `conftest.py`. Test data in `tests/data/`.
- Mark slow tests `@pytest.mark.slow` so the PR suite stays fast.
- Use `numpy.testing.assert_allclose` with an explicit tolerance for float
  comparisons, never `==`.
- Never call `plt.show()` in a test; use the `Agg` backend.

---

## Documentation

- **Docstrings** (NumPy style) are the source of truth for the API.
- **MkDocs + Material theme + mkdocstrings** builds the site; it publishes to
  GitHub Pages from CI.
- **`docs/`** holds narrative docs: quickstart, concepts (what a Voronoi
  partition *is*, what Lloyd *does*), per-model and per-controller pages, and
  "add your own controller/kinematics" extension guides.
- **`README.md`** is the shop window: what it is, one GIF, a 30-second
  quickstart, a capability matrix, a link to the docs.
- **`CHANGELOG.md`** follows [Keep a Changelog](https://keepachangelog.com);
  versions follow [SemVer](https://semver.org).
- Notebooks in `examples/` for tutorials, kept runnable end to end.

```bash
mkdocs serve   # local preview at :8000
mkdocs build   # verify it builds clean before pushing docs changes
```

A feature is not done until the docstring, the narrative doc, and the changelog
entry exist.

---

## Commit messages

Format: **`[category] short imperative description`**

```
[feature] add unicycle kinematics model
[fix] clip Voronoi cells to domain before centroid computation
[refactor] split CoverageDensity into grid and density modules
[docs] document the config file schema
[test] add property tests for cell tiling invariant
[chore] add pandas to requirements
```

### Categories

| Category | Use for |
| --- | --- |
| `[feature]` | new user-facing capability |
| `[fix]` | bug fix |
| `[refactor]` | restructuring with no behaviour change |
| `[perf]` | performance improvement |
| `[docs]` | documentation only |
| `[test]` | tests only |
| `[style]` | formatting, no logic change |
| `[ci]` | workflows, automation |
| `[build]` | packaging, dependencies, build config |
| `[chore]` | maintenance that fits nothing above |

### Rules

- Subject line ≤ 72 characters, imperative mood ("add", not "added"/"adds"),
  no trailing period.
- Body (wrapped at 72) explains **why**, not what — the diff shows what.
- Reference issues in the body: `Refs #12`, `Closes #12`.
- Breaking changes get a `BREAKING CHANGE:` paragraph in the body, and bump the
  major version.
- **One logical change per commit.** Don't mix a refactor with a fix.
- Never commit generated output, `output/*.gif` regenerated incidentally, or
  anything in `.gitignore`.

### Branches

`<category>/<short-description>` — e.g. `feature/unicycle-model`,
`fix/unbounded-voronoi-cells`.

---

## Also expected

Things that are equally part of "best practice" here:

- **`pre-commit` hooks** — ruff, ruff-format, mypy, trailing whitespace,
  end-of-file, large-file guard, and a commit-message hook enforcing the
  `[category]` prefix. Install once with `pre-commit install`.
- **CI on GitHub Actions** — lint, type-check, and test on Python 3.10–3.13;
  coverage uploaded and gated; docs built on every PR; nightly slow suite.
- **`pyproject.toml`** as the single source of packaging and tool config.
  Keep runtime dependencies minimal (numpy, scipy, matplotlib, pandas);
  anything heavier (`shapely`, `pydantic`) goes behind an optional extra with a
  pure-numpy fallback.
- **Semantic versioning** with a maintained changelog and git tags.
- **`CITATION.cff`** — academic users need to cite this.
- **Contributor-facing files** — `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`,
  issue/PR templates, `good first issue` labels.

### Numerical and scientific-code conventions

These are specific to this project and matter more than generic style:

- **Never import matplotlib inside `core/`, `partition/`, `control/`, or
  `kinematics/`.** Visualization consumes results; it is not part of the
  simulation.
- **All randomness goes through an explicit `numpy.random.Generator`** passed
  down from the simulator seed. Never call `np.random.seed()` or the global
  `np.random.*` functions — they make runs irreproducible.
- **`float64` everywhere.** Do not silently downcast.
- **Vectorize over robots and grid points**; a Python loop over grid cells will
  dominate runtime. Loops over `N` robots are acceptable when they aid clarity.
- **Compare floats with tolerances**, and treat degenerate geometry
  (collinear points, coincident robots, zero-area cells) as a case to handle
  explicitly, not an edge case to hope about.
- **Raise typed exceptions** from a `coverage_control.exceptions` module rather
  than bare `ValueError`, so users can catch meaningfully.

### Before you open a PR

```bash
ruff format . && ruff check . --fix
mypy coverage_control
pytest --cov=coverage_control --cov-report=term-missing
mkdocs build   # if docs changed
```

All four clean, coverage above the floor, changelog updated.

---

## Current tooling status

Much of the above describes the **target** state. The `pyproject.toml`, Ruff,
mypy, pre-commit, and CI configuration land in **v0.2** of
`docs/DEVELOPMENT_PLAN.md` §4. Until then, follow these conventions by hand,
and prefer landing the tooling itself over working around its absence.
