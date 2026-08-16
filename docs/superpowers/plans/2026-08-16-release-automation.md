# Release Automation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Configure Release Please to create semantic releases and publish each Release Please-created release to PyPI through Hatchling and Trusted Publishing.

**Architecture:** Keep `django_anysms.__version__` as the only version value and let Hatchling read it dynamically. A manifest-based Release Please job creates release pull requests, tags, and GitHub Releases; gated build and publish jobs then build the exact tag and upload it to PyPI with job-scoped OIDC permissions.

**Tech Stack:** Hatchling, Release Please Action v4, Python build, Twine, GitHub Actions artifacts v4, PyPA publish action v1, PyPI Trusted Publishing, pytest, PyYAML.

**Spec:** `docs/superpowers/specs/2026-08-16-release-automation-design.md`

## Global Constraints

- The first automated release is exactly `v0.1.0`.
- Only releases created by Release Please are published; manual GitHub Releases do not trigger publication.
- PyPI authentication uses Trusted Publishing/OIDC and stores no API token in GitHub.
- `django_anysms/__init__.py` is the single source of truth for the version.
- Package builds use the existing `hatchling.build` backend.
- The publish job alone receives `id-token: write`.
- Build and publish operate on the exact tag created by Release Please.
- The existing CI matrix and supported Python/Django versions remain unchanged.
- Do not perform a live PyPI upload during implementation verification.

## File map

- Modify `pyproject.toml`: declare dynamic version metadata, point Hatchling at `django_anysms/__init__.py`, and add PyYAML and Twine to test tooling.
- Modify `tests/test_package.py`: enforce the single-source Hatchling version contract.
- Create `release-please-config.json`: configure the root Python package and tag format.
- Create `.release-please-manifest.json`: bootstrap the first Python release at `0.1.0` by leaving the manifest empty.
- Create `.github/workflows/release.yml`: create releases, build tagged distributions, and publish through OIDC.
- Create `tests/test_release_configuration.py`: parse and enforce the release configuration and workflow security boundaries.
- Modify `README.md`: document the release flow and one-time GitHub/PyPI setup.

---

### Task 1: Make Hatchling read one version source

**Files:**
- Modify: `tests/test_package.py`
- Modify: `pyproject.toml`

**Interfaces:**
- Consumes: `django_anysms.__version__: str`, currently `"0.1.0"`.
- Produces: PEP 621 dynamic `version` metadata backed by `[tool.hatch.version] path = "django_anysms/__init__.py"`.

- [ ] **Step 1: Write the failing single-source test**

Replace `tests/test_package.py` with:

```python
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_package_exposes_version():
    import django_anysms

    assert django_anysms.__version__ == "0.1.0"


def test_hatchling_reads_version_from_package():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    project_table = pyproject.split("[project]", 1)[1].split("\n[", 1)[0]

    assert 'dynamic = ["version"]' in project_table
    assert "\nversion =" not in project_table
    assert (
        '[tool.hatch.version]\npath = "django_anysms/__init__.py"' in pyproject
    )
```

- [ ] **Step 2: Run the test and verify RED**

Run:

```bash
.venv/bin/python -m pytest tests/test_package.py -q
```

Expected: one failure because `[project]` still contains `version = "0.1.0"` and does not contain `dynamic = ["version"]`.

- [ ] **Step 3: Configure Hatchling dynamic versioning**

In `pyproject.toml`, replace:

```toml
version = "0.1.0"
```

with:

```toml
dynamic = ["version"]
```

Add immediately before `[tool.hatch.build.targets.wheel]`:

```toml
[tool.hatch.version]
path = "django_anysms/__init__.py"
```

Do not modify `django_anysms/__init__.py`; it remains the only literal version value.

- [ ] **Step 4: Run the focused and package tests and verify GREEN**

Run:

```bash
.venv/bin/python -m pytest tests/test_package.py tests/test_public_api.py -q
```

Expected: all selected tests pass.

- [ ] **Step 5: Verify Hatchling metadata resolves the version**

Run:

```bash
.venv/bin/python -m pip install -e .
.venv/bin/python -c 'from importlib.metadata import version; assert version("django-anysms") == "0.1.0"'
```

Expected: both commands exit successfully.

- [ ] **Step 6: Commit the version-source change**

```bash
git add pyproject.toml tests/test_package.py
git commit -m "build: use Hatchling dynamic version"
```

---

### Task 2: Configure Release Please and secure PyPI publication

**Files:**
- Modify: `pyproject.toml`
- Create: `release-please-config.json`
- Create: `.release-please-manifest.json`
- Create: `.github/workflows/release.yml`
- Create: `tests/test_release_configuration.py`

**Interfaces:**
- Consumes: Release Please root outputs `release_created` and `tag_name`; Hatchling dynamic version configuration from Task 1.
- Produces: a `v<version>` GitHub Release plus sdist/wheel workflow artifact named `python-package-distributions`; the publish job consumes that artifact under GitHub environment `pypi`.

- [ ] **Step 1: Add the YAML test dependency and failing contract tests**

Add `"PyYAML>=6.0,<7",` and `"twine>=6,<7",` to
`[project.optional-dependencies].test` in `pyproject.toml`.

Create `tests/test_release_configuration.py`:

```python
import json
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]


def read_json(path: str) -> Any:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def read_workflow() -> dict[str, Any]:
    content = (ROOT / ".github/workflows/release.yml").read_text(
        encoding="utf-8"
    )
    workflow = yaml.load(content, Loader=yaml.BaseLoader)
    assert isinstance(workflow, dict)
    return workflow


def test_release_please_bootstraps_python_010_release():
    config = read_json("release-please-config.json")

    assert config["packages"]["."] == {
        "include-component-in-tag": False,
        "include-v-in-tag": True,
        "package-name": "django-anysms",
        "release-type": "python",
    }
    assert "release-as" not in json.dumps(config)
    assert read_json(".release-please-manifest.json") == {}


def test_release_workflow_only_runs_from_main_pushes():
    workflow = read_workflow()

    assert workflow["on"] == {"push": {"branches": ["main"]}}
    assert workflow["permissions"] == {}


def test_release_job_has_only_repository_release_permissions():
    release = read_workflow()["jobs"]["release"]

    assert release["permissions"] == {
        "contents": "write",
        "issues": "write",
        "pull-requests": "write",
    }
    assert release["outputs"] == {
        "release_created": "${{ steps.release.outputs.release_created }}",
        "tag_name": "${{ steps.release.outputs.tag_name }}",
    }
    assert release["steps"] == [
        {
            "id": "release",
            "uses": "googleapis/release-please-action@v4",
            "with": {
                "config-file": "release-please-config.json",
                "manifest-file": ".release-please-manifest.json",
            },
        }
    ]


def test_build_job_builds_the_exact_release_tag():
    build = read_workflow()["jobs"]["build"]

    assert build["needs"] == "release"
    assert build["if"] == (
        "${{ needs.release.outputs.release_created == 'true' }}"
    )
    assert build["permissions"] == {"contents": "read"}

    checkout = next(
        step for step in build["steps"] if step.get("uses") == "actions/checkout@v4"
    )
    upload = next(
        step
        for step in build["steps"]
        if step.get("uses") == "actions/upload-artifact@v4"
    )

    assert checkout["with"]["ref"] == "${{ needs.release.outputs.tag_name }}"
    assert upload["with"] == {
        "name": "python-package-distributions",
        "path": "dist/",
        "if-no-files-found": "error",
    }


def test_publish_job_has_only_oidc_permission():
    publish = read_workflow()["jobs"]["publish"]

    assert publish["needs"] == "build"
    assert publish["permissions"] == {"id-token": "write"}
    assert publish["environment"] == {
        "name": "pypi",
        "url": "https://pypi.org/p/django-anysms",
    }

    actions = [step.get("uses") for step in publish["steps"]]
    assert actions == [
        "actions/download-artifact@v4",
        "pypa/gh-action-pypi-publish@release/v1",
    ]
    assert "skip-existing" not in json.dumps(publish)
```

- [ ] **Step 2: Install the updated test extra and verify RED**

Run:

```bash
.venv/bin/python -m pip install -e '.[test,twilio]'
.venv/bin/python -m pytest tests/test_release_configuration.py -q
```

Expected: tests fail because the Release Please JSON files and release workflow do not exist.

- [ ] **Step 3: Create the Release Please manifest configuration**

Create `release-please-config.json`:

```json
{
  "$schema": "https://raw.githubusercontent.com/googleapis/release-please/main/schemas/config.json",
  "packages": {
    ".": {
      "include-component-in-tag": false,
      "include-v-in-tag": true,
      "package-name": "django-anysms",
      "release-type": "python"
    }
  }
}
```

Create `.release-please-manifest.json`:

```json
{}
```

Do not configure `release-as`: the Python strategy uses `0.1.0` for its initial release and subsequently derives versions from Conventional Commits.

- [ ] **Step 4: Create the three-job release workflow**

Create `.github/workflows/release.yml`:

```yaml
name: Release

on:
  push:
    branches:
      - main

permissions: {}

jobs:
  release:
    name: Release Please
    runs-on: ubuntu-latest
    permissions:
      contents: write
      issues: write
      pull-requests: write
    outputs:
      release_created: ${{ steps.release.outputs.release_created }}
      tag_name: ${{ steps.release.outputs.tag_name }}
    steps:
      - id: release
        uses: googleapis/release-please-action@v4
        with:
          config-file: release-please-config.json
          manifest-file: .release-please-manifest.json

  build:
    name: Build distributions
    needs: release
    if: ${{ needs.release.outputs.release_created == 'true' }}
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ needs.release.outputs.tag_name }}
      - uses: actions/setup-python@v5
        with:
          python-version: "3.13"
      - name: Install build tools
        run: python -m pip install "build>=1.2,<2" "twine>=6,<7"
      - name: Build distributions with Hatchling
        run: python -m build
      - name: Validate distributions
        run: python -m twine check dist/*
      - uses: actions/upload-artifact@v4
        with:
          name: python-package-distributions
          path: dist/
          if-no-files-found: error

  publish:
    name: Publish distributions to PyPI
    needs: build
    runs-on: ubuntu-latest
    environment:
      name: pypi
      url: https://pypi.org/p/django-anysms
    permissions:
      id-token: write
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: python-package-distributions
          path: dist/
      - uses: pypa/gh-action-pypi-publish@release/v1
```

- [ ] **Step 5: Run the focused release tests and verify GREEN**

Run:

```bash
.venv/bin/python -m pytest tests/test_release_configuration.py -q
```

Expected: all five tests pass.

- [ ] **Step 6: Run static checks for the changed Python test code**

Run:

```bash
.venv/bin/python -m ruff check tests/test_release_configuration.py tests/test_package.py
.venv/bin/python -m ruff format --check tests/test_release_configuration.py tests/test_package.py
```

Expected: both commands pass. If the format check fails, run Ruff format on those two files and repeat both checks.

- [ ] **Step 7: Commit the release pipeline**

```bash
git add pyproject.toml release-please-config.json .release-please-manifest.json .github/workflows/release.yml tests/test_release_configuration.py
git commit -m "ci: automate PyPI releases with Release Please"
```

---

### Task 3: Document maintainer release setup

**Files:**
- Modify: `tests/test_release_configuration.py`
- Modify: `README.md`

**Interfaces:**
- Consumes: workflow filename `release.yml`, GitHub environment `pypi`, repository owner `davisilvarafacho`, repository name `django-anysms`.
- Produces: maintainer instructions for Conventional Commits, GitHub workflow permissions, and the matching PyPI Trusted Publisher identity.

- [ ] **Step 1: Write the failing README contract test**

Append to `tests/test_release_configuration.py`:

```python
def test_readme_documents_release_prerequisites():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    expected_fragments = (
        "## Releases",
        "Conventional Commits",
        "davisilvarafacho",
        "django-anysms",
        "release.yml",
        "pypi",
        "Trusted Publisher",
        "Allow GitHub Actions to create and approve pull requests",
    )
    for fragment in expected_fragments:
        assert fragment in readme
```

- [ ] **Step 2: Run the README test and verify RED**

Run:

```bash
.venv/bin/python -m pytest tests/test_release_configuration.py::test_readme_documents_release_prerequisites -q
```

Expected: failure because `README.md` does not contain a `## Releases` section or the setup instructions.

- [ ] **Step 3: Add the maintainer release section**

Append this section to `README.md`:

```markdown
## Releases

O projeto usa [Release Please](https://github.com/googleapis/release-please)
com Conventional Commits. Pushes em `main` atualizam uma Release PR; ao
mesclá-la, o mesmo workflow cria a tag e a GitHub Release, constrói sdist e
wheel com Hatchling e publica no PyPI via Trusted Publisher (OIDC). Releases
criadas manualmente no GitHub não são publicadas.

Antes do primeiro release:

1. Em **Settings > Actions > General > Workflow permissions**, habilite
   **Allow GitHub Actions to create and approve pull requests**.
2. Crie o environment `pypi` em **Settings > Environments**. Proteções e
   aprovação manual são opcionais.
3. No PyPI, configure um
   [Trusted Publisher](https://docs.pypi.org/trusted-publishers/adding-a-publisher/)
   — ou um pending publisher para o primeiro upload — com estes valores:

   - Owner: `davisilvarafacho`
   - Repository: `django-anysms`
   - Workflow: `release.yml`
   - Environment: `pypi`

O workflow não usa `PYPI_API_TOKEN`. A primeira Release PR publica `v0.1.0`;
as próximas versões são calculadas a partir dos commits `feat`, `fix` e
mudanças incompatíveis.
```

- [ ] **Step 4: Run the focused documentation test and verify GREEN**

Run:

```bash
.venv/bin/python -m pytest tests/test_release_configuration.py -q
```

Expected: all six tests pass.

- [ ] **Step 5: Commit the maintainer documentation**

```bash
git add README.md tests/test_release_configuration.py
git commit -m "docs: explain automated release setup"
```

---

### Task 4: Verify the complete release automation

**Files:**
- Verify only; no source files should change.

**Interfaces:**
- Consumes: all deliverables from Tasks 1–3.
- Produces: evidence that the existing library and new release pipeline are ready for repository-side setup and the first Release Please run.

- [ ] **Step 1: Run the full test suite**

```bash
.venv/bin/python -m pytest -q
```

Expected: all tests pass.

- [ ] **Step 2: Run project-wide lint, format, and type checks**

```bash
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m mypy django_anysms
```

Expected: all three commands pass with no warnings or errors.

- [ ] **Step 3: Build isolated sdist and wheel artifacts**

Run:

```bash
release_dist_dir=$(mktemp -d)
.venv/bin/python -m build --outdir "$release_dist_dir"
.venv/bin/python -m twine check "$release_dist_dir"/*
find "$release_dist_dir" -maxdepth 1 -type f -printf '%f\n' | sort
```

Expected files:

```text
django_anysms-0.1.0-py3-none-any.whl
django_anysms-0.1.0.tar.gz
```

- [ ] **Step 4: Verify wheel metadata and imports in isolation**

Continue in the same shell:

```bash
release_wheel=$(find "$release_dist_dir" -name '*.whl' -print -quit)
release_install_dir=$(mktemp -d)
release_python=$(realpath .venv/bin/python)
.venv/bin/python -m pip install --target "$release_install_dir" "$release_wheel"
(cd /tmp && PYTHONPATH="$release_install_dir" "$release_python" -c 'from importlib.metadata import version; import django_anysms; assert version("django-anysms") == django_anysms.__version__ == "0.1.0"')
```

Expected: installation and metadata/import assertion pass outside the checkout.

- [ ] **Step 5: Verify repository state and commit boundaries**

Return to the repository, then run:

```bash
git status --short --branch
git log --oneline -5
git diff --check HEAD
```

Expected: clean working tree; separate commits for dynamic versioning, release pipeline, and documentation; no whitespace errors.

- [ ] **Step 6: Record external setup still required**

In the final handoff, state explicitly that no live PyPI upload was attempted and that the maintainer must configure:

```text
GitHub environment: pypi
PyPI owner: davisilvarafacho
PyPI repository: django-anysms
PyPI workflow: release.yml
PyPI environment: pypi
GitHub repository setting: Allow GitHub Actions to create and approve pull requests
```

Also report the exact test count, build artifact names, and final commit hashes from fresh verification output.
