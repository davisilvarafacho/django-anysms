from importlib.metadata import version
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - exercised on Python 3.10
    import tomli as tomllib


ROOT = Path(__file__).resolve().parents[1]


def test_package_exposes_version():
    import django_anysms

    assert django_anysms.__version__
    assert django_anysms.__version__ == version("django-anysms")


def test_hatchling_reads_version_from_package():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project_table = pyproject["project"]

    assert project_table["dynamic"] == ["version"]
    assert "version" not in project_table
    assert pyproject["tool"]["hatch"]["version"] == {
        "path": "django_anysms/__init__.py"
    }


def test_build_backend_stays_compatible_with_pypi_publish_tools():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert pyproject["build-system"]["requires"] == ["hatchling>=1.27,<1.31"]
