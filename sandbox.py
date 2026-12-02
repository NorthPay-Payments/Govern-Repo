"""
TOOL GATEWAY (manager side): the only code that touches the NorthPay repo.

Needs a real git repo with a 'main'
branch, clones it into a throwaway workspace, and hands back a PATCH FILE
(the branch itself is deleted with the workspace). The manager then applies
that patch to its own clean clone for testing and review.

The repo you give us is never modified: we copy it first.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

# Assignment docs are not part of the code under test; drop old git history.
_IGNORE_ON_COPY = shutil.ignore_patterns(
    "__pycache__", ".git", "*.pdf", "*.pptx", "sandbox_runs")
_COMMITTER = ["-c", "user.name=NorthPay Orchestrator",
              "-c", "user.email=orchestrator@northpay.invalid"]


def git(args, cwd, input_text=None, timeout=60):
    proc = subprocess.run(["git", *args], cwd=cwd, input=input_text, text=True,
                          capture_output=True, timeout=timeout)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} failed")
    return proc.stdout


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
    """Read an artifact (such as the patch) the agent says it wrote inside the repo."""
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