import json
import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]


def read_json(path: str) -> Any:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def read_yaml(path: str) -> dict[str, Any]:
    content = (ROOT / path).read_text(encoding="utf-8")
    document = yaml.load(content, Loader=yaml.BaseLoader)
    assert isinstance(document, dict)
    return document


def read_workflow() -> dict[str, Any]:
    return read_yaml(".github/workflows/release.yml")


def action_repository(action_reference: str) -> str:
    return action_reference.split("@", maxsplit=1)[0]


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
    assert len(release["steps"]) == 1
    release_step = release["steps"][0]
    assert action_repository(release_step["uses"]) == (
        "googleapis/release-please-action"
    )
    assert release_step["id"] == "release"
    assert release_step["with"] == {
        "config-file": "release-please-config.json",
        "manifest-file": ".release-please-manifest.json",
    }


def test_release_workflow_pins_every_action_to_a_full_commit_sha():
    workflow = read_workflow()
    action_references = [
        step["uses"]
        for job in workflow["jobs"].values()
        for step in job["steps"]
        if "uses" in step
    ]

    expected_repositories = {
        "actions/checkout",
        "actions/download-artifact",
        "actions/setup-python",
        "actions/upload-artifact",
        "googleapis/release-please-action",
        "pypa/gh-action-pypi-publish",
    }
    expected_pattern = re.compile(r"([^@]+)@[0-9a-f]{40}")

    matches = [expected_pattern.fullmatch(reference) for reference in action_references]
    assert all(matches)
    repositories = [match.group(1) for match in matches if match is not None]
    assert len(repositories) == len(expected_repositories)
    assert set(repositories) == expected_repositories


def test_dependabot_updates_github_actions_weekly():
    assert read_yaml(".github/dependabot.yml") == {
        "version": "2",
        "updates": [
            {
                "package-ecosystem": "github-actions",
                "directory": "/",
                "schedule": {"interval": "weekly"},
            }
        ],
    }


def test_build_job_builds_the_exact_release_tag():
    build = read_workflow()["jobs"]["build"]

    assert build["needs"] == "release"
    assert build["if"] == ("${{ needs.release.outputs.release_created == 'true' }}")
    assert build["permissions"] == {"contents": "read"}

    checkout = next(
        step
        for step in build["steps"]
        if action_repository(step.get("uses", "")) == "actions/checkout"
    )
    setup_python = next(
        step
        for step in build["steps"]
        if action_repository(step.get("uses", "")) == "actions/setup-python"
    )
    upload = next(
        step
        for step in build["steps"]
        if action_repository(step.get("uses", "")) == "actions/upload-artifact"
    )
    commands = {step["run"] for step in build["steps"] if "run" in step}

    assert checkout["with"]["ref"] == "${{ needs.release.outputs.tag_name }}"
    assert setup_python["with"]["python-version"] == "3.13"
    assert "python -m build" in commands
    assert "python -m twine check dist/*" in commands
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

    action_repositories = [
        action_repository(step["uses"]) for step in publish["steps"] if "uses" in step
    ]
    assert action_repositories == [
        "actions/download-artifact",
        "pypa/gh-action-pypi-publish",
    ]
    download, pypi_publish = publish["steps"]
    assert download["with"] == {
        "name": "python-package-distributions",
        "path": "dist/",
    }
    assert pypi_publish["with"]["packages-dir"] == "dist/"
    assert "skip-existing" not in json.dumps(publish)
