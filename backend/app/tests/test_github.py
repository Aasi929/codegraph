from pathlib import Path

import pytest

from app.services.analyzer import analyze_repository
from app.services.github import is_github_reference, parse_github_url


def test_parse_repository_tree_and_commit_urls():
    repo = parse_github_url("https://github.com/pallets/flask.git")
    assert repo.owner == "pallets"
    assert repo.repo == "flask"
    assert repo.clone_url == "https://github.com/pallets/flask.git"
    assert repo.ref is None

    tree = parse_github_url("https://github.com/pallets/flask/tree/main/src/flask")
    assert tree.candidates[0] == ("main/src/flask", None)
    assert ("main", "src/flask") in tree.candidates

    commit = parse_github_url("https://github.com/pallets/flask/commit/0123456789abcdef")
    assert commit.ref == "0123456789abcdef"
    assert commit.subpath is None

    ssh = parse_github_url("git@github.com:pallets/flask.git")
    assert ssh.clone_url == "https://github.com/pallets/flask.git"
    assert is_github_reference("github.com/pallets/flask")


@pytest.mark.parametrize(
    "value",
    [
        "https://gitlab.com/pallets/flask",
        "https://user:token@github.com/pallets/flask",
        "https://github.com/pallets",
        "https://github.com/pallets/flask/tree/../secrets",
        "file:///tmp/flask",
        "git@github.com:not a repo",
    ],
)
def test_reject_non_public_github_urls(value):
    with pytest.raises(ValueError):
        parse_github_url(value)


def test_analysis_clones_github_url(tmp_path, monkeypatch):
    def fake_clone(value, clone_root, timeout):
        spec = parse_github_url(value)
        repo = tmp_path / "repo"
        repo.mkdir()
        (repo / "app.py").write_text("def ready():\n    return 1\n")
        return spec, repo

    monkeypatch.setattr("app.services.analyzer.clone_github_repository", fake_clone)
    result = analyze_repository(
        "https://github.com/pallets/flask",
        tmp_path,
        10,
        1000,
        clone_root=tmp_path / "clones",
    )
    assert result["metrics"]["files"] == 1
    assert result["repository"] == "pallets/flask"
    assert result["source"]["type"] == "github"
    assert result["source"]["url"] == "https://github.com/pallets/flask"


def test_clone_fetches_validated_url(tmp_path, monkeypatch):
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        dest = Path(kwargs["cwd"])
        if command[:2] == ["git", "init"]:
            (dest / ".git").mkdir()
        completed = type("Completed", (), {"returncode": 0, "stderr": "", "stdout": ""})()
        return completed

    monkeypatch.setattr("app.services.github.subprocess.run", fake_run)
    from app.services.github import clone_github_repository

    spec, path = clone_github_repository("https://github.com/octocat/Hello-World", tmp_path, 5)
    assert spec.display == "octocat/Hello-World"
    assert path.is_dir()
    assert ["git", "fetch", "--depth", "1", "origin", "HEAD"] in calls
    assert all(spec.clone_url == command[-1] for command in calls if command[:3] == ["git", "remote", "add"])


def test_analyze_rejects_credentials_and_private_protocols(tmp_path):
    with pytest.raises(ValueError):
        analyze_repository(
            "https://token@github.com/pallets/flask",
            tmp_path,
            100,
            100000,
            clone_root=tmp_path / "clones",
        )
