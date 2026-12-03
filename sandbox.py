
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

# Assignment docs are not part of the code under test; drop old git history.
_IGNORE_ON_COPY = shutil.ignore_patterns(
    "__pycache__", ".git", "*.pdf", "*.pptx", "sandbox_runs", "artifacts")
_COMMITTER = ["-c", "user.name=NorthPay Orchestrator",
              "-c", "user.email=orchestrator@northpay.invalid"]


def git(args, cwd, input_text=None, timeout=60):
    proc = subprocess.run(["git", *args], cwd=cwd, input=input_text, text=True,
                          capture_output=True, timeout=timeout)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout


def head_commit(repo):
    """The full commit id the repo is currently on."""
    return git(["rev-parse", "HEAD"], repo).strip()


def prepare_repo(repo_src):
    """Copy the repo into a fresh git repository whose only branch is 'main'."""
    root = tempfile.mkdtemp(prefix="northpay_repo_")
    repo = os.path.join(root, "repo")
    shutil.copytree(repo_src, repo, ignore=_IGNORE_ON_COPY)
    git(["init", "-q"], repo)
    git(["symbolic-ref", "HEAD", "refs/heads/main"], repo)
    git(["add", "--all"], repo)
    git([*_COMMITTER, "commit", "-q", "-m", "baseline"], repo)
    return repo


def clone_workspace(repo):
    """A clean, throwaway clone of the repo's main branch."""
    root = tempfile.mkdtemp(prefix="northpay_ws_")
    workspace = os.path.join(root, "ws")
    git(["clone", "-q", "--no-hardlinks", repo, workspace], root)
    return workspace


def destroy_workspace(path):
    """Delete a workspace (or prepared repo) and its temp folder."""
    shutil.rmtree(os.path.dirname(path), ignore_errors=True)


def read_artifact(repo, uri):
    """Read an artifact (patch, check report) the agent says it wrote inside the repo."""
    root = os.path.realpath(repo)
    full = os.path.realpath(os.path.join(root, uri))
    if not full.startswith(root + os.sep):
        raise RuntimeError(f"artifact path escapes the repo: {uri}")
    with open(full, "r", encoding="utf-8") as f:
        return f.read()


def patch_paths(patch_text):
    """Which files does this patch touch?"""
    return sorted(set(re.findall(r"^diff --git a/\S+ b/(\S+)$", patch_text, re.MULTILINE)))


def apply_patch(workspace, patch_text):
    git(["apply", "--whitespace=nowarn", "-"], workspace, input_text=patch_text)


def run_command(command, cwd, timeout=60):
    """Run ONE check command from trusted configuration. Never runs ticket text.
    Returns a check-report entry: command, status (passed|failed), exit_code, log."""
    argv = shlex.split(command)
    if argv and argv[0] == "python":
        argv[0] = sys.executable
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    try:
        proc = subprocess.run(argv, cwd=cwd, capture_output=True, text=True,
                              timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"command": command, "status": "failed", "exit_code": None,
                "log": f"timed out after {timeout}s"}
    except OSError as e:
        return {"command": command, "status": "failed", "exit_code": None, "log": str(e)}
    log = (proc.stdout + proc.stderr).strip()[-2000:]
    return {"command": command, "status": "passed" if proc.returncode == 0 else "failed",
            "exit_code": proc.returncode, "log": log}


def run_tests(workspace, timeout=60):
    """Run the repo's own tests. Returns (passed, output)."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
            cwd=workspace, capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return False, f"tests timed out after {timeout}s"
    return proc.returncode == 0, (proc.stdout + proc.stderr)