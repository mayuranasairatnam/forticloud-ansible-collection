"""
Exercise automatic versioning and retries against disposable local Git repositories.
"""

from pathlib import Path
import subprocess

import pytest
import yaml

from tools.prepare_release import next_version, parse_version, prepare


@pytest.mark.parametrize(
    "current,tags,expected",
    [
        ("1.0.0", [], "1.0.0"),
        ("1.0.0", ["v1.0.0"], "1.0.1"),
        ("1.0.0", ["v1.0.9", "v1.0.10", "v1.0.2"], "1.0.11"),
        ("2.0.0", ["v1.4.9"], "2.0.0"),
        ("1.0.0", ["v1.0.0-rc1", "unrelated", "v01.0.0"], "1.0.0"),
    ],
)
def test_next_version(current, tags, expected):
    assert next_version(current, tags) == expected


@pytest.mark.parametrize("value", ["1.0", "v1.0.0", "1.0.0-beta", "01.0.0", 1])
def test_invalid_version_is_rejected(value):
    with pytest.raises(ValueError):
        parse_version(value)


@pytest.fixture
def repository(tmp_path, monkeypatch):
    remote = tmp_path / "remote.git"
    checkout = tmp_path / "checkout"

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=checkout, text=True).strip()

    subprocess.run(
        ["git", "init", "--bare", str(remote)], check=True, capture_output=True
    )
    checkout.mkdir()
    git("init", "-b", "main")
    git("config", "user.name", "Release Test")
    git("config", "user.email", "release@example.com")
    git("remote", "add", "origin", str(remote))
    metadata = checkout / "galaxy.yml"
    metadata.write_text("---\nnamespace: netauto\nname: forticloud\nversion: 1.0.0\n")
    git("add", "galaxy.yml")
    git("commit", "-m", "Initial collection")
    git("push", "-u", "origin", "main")
    monkeypatch.chdir(checkout)
    return git


def push_release(git, outputs):
    git(
        "push",
        "--atomic",
        "origin",
        "HEAD:refs/heads/main",
        "refs/tags/" + outputs["tag"],
    )


def test_first_release_and_retry_reuse_the_same_tag(repository):
    git = repository
    source = git("rev-parse", "HEAD")
    result = prepare(source)
    assert result["tag"] == "v1.0.0"
    assert result["artifact"] == "dist/netauto-forticloud-1.0.0.tar.gz"
    assert git("rev-parse", "HEAD") == source
    push_release(git, result)
    assert prepare(source) == result


def test_next_push_bumps_metadata_and_retry_recovers_release_commit(repository):
    git = repository
    first = prepare(git("rev-parse", "HEAD"))
    push_release(git, first)
    git("checkout", "main")
    Path("README.md").write_text("New collection content\n")
    git("add", "README.md")
    git("commit", "-m", "Update collection")
    git("push", "origin", "main")
    source = git("rev-parse", "HEAD")
    result = prepare(source)
    assert result["version"] == "1.0.1"
    assert yaml.safe_load(Path("galaxy.yml").read_text())["version"] == "1.0.1"
    assert git("rev-parse", "HEAD^") == source
    assert git("diff", "--name-only", source, "HEAD") == "galaxy.yml"
    push_release(git, result)
    assert prepare(source) == result
    assert git("tag", "--list").splitlines() == ["v1.0.0", "v1.0.1"]


def test_stale_validated_commit_does_not_release_newer_unvalidated_content(repository):
    git = repository
    stale_source = git("rev-parse", "HEAD")
    Path("README.md").write_text("Newer changes\n")
    git("add", "README.md")
    git("commit", "-m", "Newer unvalidated changes")
    git("push", "origin", "main")
    assert prepare(stale_source) == {"release": "false"}
    assert git("tag", "--list") == ""
