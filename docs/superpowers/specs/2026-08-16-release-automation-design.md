# django-anysms release automation design

**Date:** 2026-08-16  
**Status:** Approved

## Goal

Automate semantic releases for `django-anysms` with Release Please and publish
every Release Please-created version to PyPI. Package builds continue to use
Hatchling, and PyPI authentication uses Trusted Publishing (OIDC), with no API
token stored in GitHub.

The first automated release must be `v0.1.0`. Manually created GitHub releases
are outside this automation.

## Version ownership

`django_anysms/__init__.py` is the single source of truth for the package
version. `pyproject.toml` declares `version` as dynamic and configures
Hatchling to read `django_anysms.__version__` through `[tool.hatch.version]`.

Release Please's Python strategy discovers the normalized package directory
from the project name and updates `django_anysms/__init__.py`. It detects the
dynamic version in `pyproject.toml` and deliberately leaves that file's version
metadata unchanged. This avoids maintaining the same version in two files.

## Release Please configuration

The repository uses manifest configuration:

- `release-please-config.json` configures the root package (`.`) with the
  `python` release type and `django-anysms` package name.
- `.release-please-manifest.json` starts empty. The Python strategy's initial
  release version is `0.1.0`, so no persistent `release-as` override is needed.
- Tags include the conventional `v` prefix and no component prefix, producing
  `v0.1.0`, `v0.2.0`, and so on.
- Version bumps and release notes are derived from Conventional Commits.
- Release Please creates and maintains `CHANGELOG.md` in its release pull
  requests.

The Release Please workflow runs on pushes to `main`. It uses the repository's
built-in `GITHUB_TOKEN`, with only `contents: write`, `issues: write`, and
`pull-requests: write`. Because artifacts created by `GITHUB_TOKEN` do not
trigger a second release-event workflow, building and publishing remain in the
same workflow run.

## Build and publication workflow

`.github/workflows/release.yml` contains three jobs with separate permissions:

1. `release-please` opens or updates the release pull request. After that pull
   request is merged, it creates the Git tag and GitHub Release and exposes
   `release_created` and `tag_name` outputs.
2. `build` runs only when `release_created` is true. It checks out the exact
   release tag, installs the standard Python build frontend, runs
   `python -m build`, validates the generated distributions, and uploads
   `dist/` as an internal workflow artifact.
3. `publish` downloads that artifact and publishes it with
   `pypa/gh-action-pypi-publish@release/v1`. This job alone receives
   `id-token: write` and uses the GitHub environment `pypi`.

The PyPI environment URL points to `https://pypi.org/p/django-anysms`. The
existing CI workflow remains responsible for the test matrix, linting, typing,
and ordinary build verification.

## Failure behavior and safety

- A failed build prevents publication.
- A failed PyPI upload fails the workflow and does not silently skip the
  release.
- PyPI rejects an already-published immutable version; the workflow does not
  enable `skip-existing`.
- The publish job does not check out source code or receive repository write
  permissions.
- Only Release Please-created releases publish; manual GitHub releases have no
  publication trigger.
- The exact release tag is built, so a later `main` commit cannot change an
  artifact for an existing release.

## Repository and PyPI setup

Before the first release, the maintainer must:

1. Allow GitHub Actions to create pull requests in the repository settings.
2. Create or confirm the GitHub environment named `pypi`.
3. Configure the PyPI Trusted Publisher for owner `davisilvarafacho`, repository
   `django-anysms`, workflow `release.yml`, and environment `pypi`. A pending
   publisher may be used if the PyPI project does not exist yet.

These steps are documented in the README because they cannot be completed by a
repository commit alone.

## Validation

Implementation verification must demonstrate:

- Hatchling resolves version `0.1.0` from `django_anysms/__init__.py`.
- The existing test, Ruff, and mypy suites still pass.
- Both sdist and wheel build successfully through `python -m build`.
- Distribution metadata reports version `0.1.0` and expected package contents.
- Release Please JSON and GitHub Actions YAML are syntactically valid.
- Workflow conditions, permissions, tag checkout, artifact handoff, PyPI
  environment, and OIDC publisher action match this design.

No live PyPI upload is performed during local verification.

## References

- [Release Please Action](https://github.com/googleapis/release-please-action)
- [Release Please manifest configuration](https://github.com/googleapis/release-please/blob/main/docs/manifest-releaser.md)
- [Release Please Python strategy](https://github.com/googleapis/release-please/blob/main/src/strategies/python.ts)
- [Hatch version source configuration](https://hatch.pypa.io/dev/version/)
- [PyPI Trusted Publishing](https://docs.pypi.org/trusted-publishers/using-a-publisher/)
- [Adding a PyPI Trusted Publisher](https://docs.pypi.org/trusted-publishers/adding-a-publisher/)
