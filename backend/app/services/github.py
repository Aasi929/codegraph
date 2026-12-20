import hashlib
import os
import re
import shutil
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

_OWNER = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?"
_REPO = r"[A-Za-z0-9._-]{1,100}"
_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


@dataclass(frozen=True)
class GitHubRepo:
    owner: str
    repo: str
    ref: str | None
    subpath: str | None
    clone_url: str
    candidates: tuple[tuple[str | None, str | None], ...] = ()

    @property
    def display(self) -> str:
        label = f"{self.owner}/{self.repo}"
        if self.ref:
            label = f"{label}@{self.ref}"
        if self.subpath:
            label = f"{label}/{self.subpath}"
        return label


def is_github_reference(value: str) -> bool:
    text = value.strip()
    lowered = text.lower()
    return lowered.startswith("git@github.com:") or "github.com/" in lowered or lowered.startswith("github.com/")


def parse_github_url(value: str) -> GitHubRepo:
    text = value.strip()
    if not text or any(char in text for char in "\r\n\x00"):
        raise ValueError("Invalid GitHub URL.")
    if text.startswith("git@github.com:"):
        match = re.fullmatch(rf"git@github\.com:({_OWNER})/({_REPO})(?:\.git)?/?", text)
        if not match:
            raise ValueError("GitHub SSH URLs must look like git@github.com:owner/repo.git.")
        owner, repo = match.group(1), match.group(2).removesuffix(".git")
        return _repo(owner, repo, None, None)

    if "://" not in text and text.lower().startswith("github.com/"):
        text = "https://" + text
    parsed = urlparse(text)
    if parsed.scheme not in {"https", "http"}:
        raise ValueError("Only public https://github.com repository URLs are supported.")
    if parsed.username or parsed.password:
        raise ValueError("Remove credentials from the GitHub URL. Only public repositories can be analysed.")
    host = (parsed.hostname or "").lower()
    if host not in {"github.com", "www.github.com"}:
        raise ValueError("Only github.com repository URLs can be analysed.")

    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2:
        raise ValueError("GitHub URL must include an owner and repository.")
    owner, repo = parts[0], parts[1].removesuffix(".git")
    if not re.fullmatch(_OWNER, owner) or not re.fullmatch(_REPO, repo):
        raise ValueError("Invalid GitHub owner or repository name.")

    ref = None
    subpath = None
    candidates: tuple[tuple[str | None, str | None], ...] = ((None, None),)
    if len(parts) > 2:
        kind = parts[2]
        if kind not in {"tree", "blob", "commit"} or len(parts) < 4:
            raise ValueError("GitHub URL must point at a repository, branch, commit, or directory.")
        tail = [_validate_segment(part, "ref" if index == 0 else "path") for index, part in enumerate(parts[3:])]
        if kind == "commit" and len(tail) != 1:
            raise ValueError("GitHub commit URLs cannot include a file path.")
        if kind == "tree":
            candidates = tuple(
                ("/".join(tail[:index]), "/".join(tail[index:]) or None)
                for index in range(len(tail), 0, -1)
            )
        else:
            candidates = ((tail[0], None),)
        ref, subpath = candidates[0]
    return _repo(owner, repo, ref, subpath, candidates)


def clone_github_repository(value: str, clone_root: Path, timeout: int) -> tuple[GitHubRepo, Path]:
    spec = parse_github_url(value)
    clone_root = clone_root.expanduser().resolve()
    clone_root.mkdir(parents=True, exist_ok=True)
    key = f"{spec.owner}/{spec.repo}@{spec.ref or 'HEAD'}"
    digest = hashlib.sha256(key.encode()).hexdigest()[:16]
    dest = clone_root / f"{spec.owner}-{spec.repo}-{digest}"
    if clone_root not in dest.parents:
        raise ValueError("Clone directory escapes the configured clone root.")

    with _lock_for(str(dest)):
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GIT_ASKPASS"] = "echo"
        env["GCM_INTERACTIVE"] = "never"
        _git(["git", "init"], dest, env, timeout)
        _git(["git", "remote", "add", "origin", spec.clone_url], dest, env, timeout)
        resolved = _fetch_first_candidate(spec, dest, env, timeout)
        _git(["git", "-c", "advice.detachedHead=false", "checkout", "--detach", "FETCH_HEAD"], dest, env, timeout)
        spec = resolved

    target = dest
    if spec.subpath:
        target = (dest / spec.subpath).resolve()
        if target != dest and dest not in target.parents:
            raise ValueError("GitHub path escapes the cloned repository.")
        if not target.is_dir():
            raise ValueError("GitHub URL does not point at a directory in the repository.")
    return spec, target


def _repo(
    owner: str,
    repo: str,
    ref: str | None,
    subpath: str | None,
    candidates: tuple[tuple[str | None, str | None], ...] | None = None,
) -> GitHubRepo:
    return GitHubRepo(
        owner=owner,
        repo=repo,
        ref=ref,
        subpath=subpath,
        clone_url=f"https://github.com/{owner}/{repo}.git",
        candidates=candidates or ((ref, subpath),),
    )


def _fetch_first_candidate(spec: GitHubRepo, dest: Path, env: dict[str, str], timeout: int) -> GitHubRepo:
    attempts = spec.candidates or ((spec.ref, spec.subpath),)
    last_error: ValueError | None = None
    for ref, subpath in attempts:
        try:
            _git(["git", "fetch", "--depth", "1", "origin", ref or "HEAD"], dest, env, timeout)
        except ValueError as exc:
            last_error = exc
            continue
        return GitHubRepo(spec.owner, spec.repo, ref, subpath, spec.clone_url, attempts)
    raise last_error or ValueError("Could not clone that GitHub repository.")


def _validate_segment(value: str, kind: str) -> str:
    if (
        not value
        or value in {".", ".."}
        or value.startswith("-")
        or not re.fullmatch(r"[A-Za-z0-9._+-]+", value)
    ):
        raise ValueError(f"Invalid GitHub {kind}.")
    return value


def _lock_for(key: str) -> threading.Lock:
    with _LOCKS_GUARD:
        lock = _LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _LOCKS[key] = lock
        return lock


def _git(command: list[str], cwd: Path, env: dict[str, str], timeout: int) -> None:
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            timeout=timeout,
            capture_output=True,
            text=True,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("GitHub clone timed out.") from exc
    except FileNotFoundError as exc:
        raise ValueError("git is not installed on the analysis server.") from exc
    if completed.returncode != 0:
        lines = (completed.stderr or completed.stdout or "clone failed").strip().splitlines()
        detail = lines[-1].strip() if lines else "clone failed"
        if len(detail) > 240:
            detail = detail[:240]
        raise ValueError(f"Could not clone that GitHub repository. {detail}")
