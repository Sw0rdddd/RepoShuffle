<div align="center">

# RepoShuffle

**Reshape Python and Java source trees. Preserve logical identities.**

[![Version](https://img.shields.io/badge/version-0.6.0-2563eb?style=for-the-badge)](pyproject.toml)
[![Python](https://img.shields.io/badge/Python-3.10–3.13-3776ab?style=for-the-badge&logo=python&logoColor=white)](pyproject.toml)
[![Languages](https://img.shields.io/badge/targets-Python%20%7C%20Java-0f766e?style=for-the-badge)](docs/architecture.md)
[![Interface](https://img.shields.io/badge/interface-CLI%20%2F%20API-475569?style=for-the-badge)](#python-api)
[![CI](https://img.shields.io/github/actions/workflow/status/Sw0rdddd/RepoShuffle/ci.yml?branch=main&style=for-the-badge&label=checks)](https://github.com/Sw0rdddd/RepoShuffle/actions/workflows/ci.yml)

**English** · [简体中文](README_zh.md) · [Docs](docs/README.md) · [Evaluation](docs/evaluation.md) · [Limitations](docs/limitations.md) · [Review](docs/review.md)

</div>

---

<div align="center">

| Mode | Scope | Behavior |
| :---: | :---: | :--- |
| **Flat** | Python | Collect implementation files at one level; resolve duplicate names with numeric suffixes |
| **Random** | Python & Java | Generate deterministic grouped directory trees controlled by `seed`, `complexity`, and `max-depth` |

</div>

> For **Python**, packages within one source root share an allocation pool while independent roots stay separate (Flit keeps single-package delivery boundaries). Tests, docs, resources, and configuration stay in place by default; output is self-contained with logical imports preserved, physical imports aliased to canonical module identities, and extensible namespace paths.

## Quick start

Install from the repository root (Python 3.10–3.13; a virtual environment is recommended):

```bash
python -m pip install .

# Inspect discovery and preservation reasons without writing files
reposhuffle inspect ./demo

# Preview the layout and static checks
reposhuffle shuffle ./demo --mode random --seed 42 --dry-run

# Generate a random layout, or flatten implementation code
reposhuffle shuffle ./demo --mode random --seed 42
reposhuffle shuffle ./demo --mode flat
```

By default, paired output is created beside the input. **The original project is unchanged; existing output is never overwritten.**

```text
demo-shuffled/
├── original/       # Original structure snapshot
├── shuffled/       # Complete reorganized project
└── manifest.json   # Parameters, mappings, preservation reasons, and static checks
```

Verify the transformed snapshot in a separate virtual environment following the original project's workflow:

```bash
cd ./demo-shuffled/shuffled
python -m pip install -e .
python -m pytest tests/
```

## Java (random mode)

```bash
reposhuffle shuffle ./java-demo --language java --mode random --seed 42 --dry-run
reposhuffle shuffle ./java-demo --language java --mode random --seed 42
```

Java support targets recursive Maven/Gradle production source collection, preserving filenames, source bytes, and `package` declarations. Tests, resources, and descriptors stay in place; no runtime loader or original-path source copies are generated. Planning requires no JDK and does **not** compile Java.

- Only one language is transformed at a time; auto-detection prioritizes root build metadata and requires `--language` on ambiguous mixed repositories.
- Projects containing both `pom.xml` and `build.gradle(.kts)` can select a build system explicitly via `[java] build-system = "maven" | "gradle"` in `reposhuffle.toml`.
- See the [Java guide](docs/java.md), [adapter architecture](docs/architecture.md), and [review log](docs/review.md) (Chinese) for boundaries and fixes.

## Random layout examples

Both use `random` mode, `seed=42`, default `complexity=0.7`, `max-depth=3`, and layout version 5 (only source files shown; preserved empty Java directories omitted):
- **Python**: eight modules, generated with 0.3.4 (historical illustration, not a 0.6.0 validation record).
- **Java**: eight production files, generated with 0.4.1 under `src/main/java`; original package-path suffixes are preserved, and `max-depth` governs only the numbered tree.

```text
# Python: original    # Python: random                # Java: original            # Java: random
sample/               sample/                         src/main/java/              src/main/java/
├── __init__.py       ├── __init__.py                 └── demo/                   └── demo/
├── api.py            ├── _internal_runtime.py            ├── Main.java               └── _internal_code/
├── cache.py          ├── _internal_routes.py             ├── api/                        ├── demo/
├── client.py         └── _internal_code/                 │   └── Client.java             │   ├── api/
├── config.py             ├── __init__.py                 ├── core/                       │   │   └── Client.java
├── errors.py             ├── _internal_aliases.py        │   ├── Cache.java              │   ├── core/
├── models.py             ├── api.py                      │   └── Engine.java             │   │   └── Engine.java
├── parser.py             ├── client.py                   ├── model/                      │   ├── model/
└── utils.py              ├── errors.py                   │   ├── Config.java             │   │   └── Config.java
                          ├── parser.py                   │   └── User.java               │   └── util/
                          └── module_1/                   └── util/                       │       └── Parser.java
                              ├── __init__.py                 ├── Parser.java             └── module_1/
                              ├── cache.py                    └── Strings.java                └── demo/
                              ├── config.py                                                       ├── Main.java
                              ├── models.py                                                       ├── core/
                              └── utils.py                                                        │   └── Cache.java
                                                                                                  ├── model/
                                                                                                  │   └── User.java
                                                                                                  └── util/
                                                                                                      └── Strings.java
```

- **Python**: public imports like `from sample.cache import VALUE` stay unchanged; runtime/routes/aliases support files must be kept.
- **Java**: only physical paths change (`Cache.java` moves to `demo/_internal_code/module_1/demo/core/Cache.java` while keeping `package demo.core;`). `pom.xml`, `src/test/java`, and `src/main/resources` stay in place.

## CLI options

| Option | Description |
| :--- | :--- |
| `--language auto\|python\|java` | Select one language; default `auto`; Java supports `random` only |
| `--source-dir RELATIVE_PATH` | Explicit production source root relative to the selected project; repeatable; does not modify builds |
| `--mode flat\|random` | Defaults to `random` for `shuffle`; add to `inspect` for a full plan |
| `--seed INTEGER` | Random seed; generated and recorded if omitted; requires `--mode` on `inspect` |
| `--max-depth 1..5` | Maximum numbered-tree depth, default `3`; Java package suffixes are additional |
| `--complexity 0..1` | Random mode only, default `0.7`; higher values favor smaller groups and deeper branching |
| `--subproject RELATIVE_PATH` | Select one independent project inside a workspace; only that project is snapshotted |
| `--include PATH_OR_PATTERN` | Select implementation files to move (`**` supports zero-depth matching); repeatable |
| `--exclude PATH_OR_PATTERN` | Keep matching files/directories in place (still copied); repeatable |
| `-o, --output PATH` | Paired output container; parent must exist; `shuffle` only |
| `--dry-run` | Analyze without writing output; `shuffle` only |
| `--version` / `--help` | Show version / help |

```bash
# Tune the tree and choose an output location
reposhuffle shuffle ./demo --seed 42 --complexity 0.85 --max-depth 2 -o ./results/demo-pair

# Process one project inside a workspace
reposhuffle shuffle ./workspace --subproject services/api --seed 42

# Select implementation areas with repeatable include / exclude globs
reposhuffle shuffle ./demo --include 'backend/**/*.py' --exclude 'backend/vendor/**'
```

<details>
<summary><strong>Choosing <code>--subproject</code> vs. <code>--source-dir</code></strong></summary>

One selects the project boundary; the other specifies where production sources live inside it. Standard layouts (`src/`, `src/main/java`) are auto-detected, so usually neither is needed.

```text
workspace/                         # Input directory
└── services/api/                  # Independently buildable project (--subproject services/api)
    ├── pom.xml
    └── src/
        ├── main/java/             # Production source root (--source-dir src/main/java)
        └── test/java/             # Tests stay in place
```

- `--subproject services/api` snapshots only `workspace/services/api`. Do not isolate a module that still requires an external parent POM or sibling modules.
- `--source-dir src/main/java` replaces default discovery scope without copying only that directory or modifying Maven/Gradle build scripts.
- To limit which files move, use `--include` / `--exclude`, not a broader or narrower source root. Known Maven compiler roots reject widening/narrowing (e.g. `src` or a package subdirectory).

</details>

<details>
<summary><strong>Source selection, layout &amp; documentation rules</strong></summary>

- Discovery uses packaging metadata (`pyproject.toml`, `setup.cfg`, `pom.xml` including local parent inheritance, Gradle build scripts) and implementation directories. Configure `[tool.reposhuffle] source-dirs` (Python) or `[java] source-dirs` / `build-system` in `reposhuffle.toml` (Java) when needed.
- Root and nested `.gitignore` files are respected (including `!` negation); matches stay in place even if tracked or selected by `--include`. Virtual environments (`venv`/`env`) are detected by environment markers rather than hiding source packages named `env`.
- `--include` never relocates tests (`tests/`, `test_*.py`, `*_test.py`), docs, or fixtures. Git history, caches, and generated build outputs are excluded.
- Implementations move into `_internal_code/` (case-insensitive collision-safe suffixing). Layout version is `5`; manifest schema is `4`.
- In `.md` / `.markdown`, unambiguous local file links and reference definitions are updated and audited in `manifest.json`; code blocks, inline code, HTML, directory links, and other doc formats emit `DOCUMENTATION_PATH` warnings without modification. Non-UTF-8 documents emit `DOCUMENTATION_ENCODING`.

</details>

Also available as `python -m reposhuffle`. Results are JSON on stdout; exit code `0` indicates success, `2` indicates an input, conversion, or file error.

## Python API

```python
from reposhuffle import apply_plan, build_plan, inspect_project

inspection = inspect_project("./demo")
plan = build_plan(
    "./demo",
    mode="random",
    seed=42,
    max_depth=3,
    complexity=0.7,
    include=["backend/**/*.py", "lib/**"],
    exclude=["backend/vendor/**"],
)
if plan.ok:
    output = apply_plan(plan, output="./results/demo-pair")
else:
    report = plan.to_dict()
```

- `inspect_project`: read-only source discovery and preservation reasons.
- `build_plan`: read-only planning; modified files are rendered in memory while unchanged assets stay disk-backed. No target code is executed.
- `apply_plan`: publishes paired snapshots with streaming hash verification; rejects stale inputs or modified plans.

## Validation boundaries

Conversion runs Python static compilation or Java source-byte/boundary checks plus shared target and inventory checks. **It does not prove functional equivalence, install dependencies, or run target tests.** File and traceback paths change; source scanning, custom loaders, special builds, and type checkers may need adaptation. Symbolic links are not followed. This is not source encryption.

**0.6.0** resolves audit findings across shared traversal/glob/encoding handling, Python runtime path hooks, static path analysis, modern PEP 621 / Hatch / Poetry / setuptools delivery, and Java Maven multi-execution / parent POM inheritance / Gradle DSL & text-block anchor scanning. See the [0.6.0 validation record](docs/evaluation-0.6.0.md), [evaluation guide](docs/evaluation.md), [limitations](docs/limitations.md), and [review log](docs/review.md) (Chinese). Full real-repository results belong exclusively to Actions runs for the corresponding commit.

## Development

```bash
python -m pip install -e '.[dev]'
python -m ruff check src tests scripts
python -m ruff format --check src tests scripts
python -c "from pathlib import Path; Path('.tmp').mkdir(exist_ok=True)"
python -m pytest -q --basetemp=.tmp/pytest
python -m build --outdir .tmp/dist
```

CI runs on Windows / Linux × Python 3.10–3.13 (`checks`), plus pinned 10-repo Python and 10-repo Java compatibility matrices ([`evaluation/python.json`](evaluation/python.json), [`evaluation/java.json`](evaluation/java.json), [`scripts/evaluate.py`](scripts/evaluate.py)) executed in GitHub Actions.
