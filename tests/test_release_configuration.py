import json
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]


def read_json(path: str) -> Any:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def read_workflow() -> dict[str, Any]:
    content = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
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
    assert build["if"] == ("${{ needs.release.outputs.release_created == 'true' }}")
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
