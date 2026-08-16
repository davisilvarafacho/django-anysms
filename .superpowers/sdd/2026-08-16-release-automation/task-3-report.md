# Task 3 — Maintainer release setup

## Implementation

- Added the approved `## Releases` section to `README.md`.
- Documented Conventional Commits and the Release Please flow from `main` through Release PR merge, tag/GitHub Release creation, Hatchling sdist/wheel builds, and PyPI publication through Trusted Publisher (OIDC).
- Documented that manually created GitHub releases are not published.
- Documented the required GitHub Actions workflow permission, the `pypi` environment, and PyPI Trusted Publisher identity:
  - Owner: `davisilvarafacho`
  - Repository: `django-anysms`
  - Workflow: `release.yml`
  - Environment: `pypi`
- Documented that no `PYPI_API_TOKEN` is used and that the first Release PR publishes `v0.1.0`.
- Per the binding ruling, did not add or modify an automated test checking README substrings.

## Commands and results

- `.venv/bin/python -m pytest tests/test_release_configuration.py -q` — **5 passed**.
- `.venv/bin/python -m pytest -q` — **70 passed**.
- `git diff -- README.md` — reviewed the section and confirmed only the intended documentation was added.

## Files changed

- `README.md`
- `.superpowers/sdd/2026-08-16-release-automation/task-3-report.md` (this report)

`tests/test_release_configuration.py` was intentionally left unchanged.

## Documentation self-review

- Conventional Commits: covered.
- Release Please-created releases only: covered; manually created releases are explicitly excluded.
- Hatchling builds: covered.
- OIDC without an API token: covered; `PYPI_API_TOKEN` is explicitly excluded.
- GitHub environment `pypi`: covered.
- Trusted Publisher owner `davisilvarafacho`: covered.
- Trusted Publisher repository `django-anysms`: covered.
- Trusted Publisher workflow `release.yml`: covered.
- Trusted Publisher environment `pypi`: covered.
- GitHub Actions permission to create and approve pull requests: covered verbatim.
- First release `v0.1.0`: covered.

## Concerns

None. The README documentation is prose and was reviewed against the approved requirements; regression coverage remains green.
