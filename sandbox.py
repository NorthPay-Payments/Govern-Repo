"""
TOOL GATEWAY (manager side): the only code that touches the NorthPay repo.

Mirrors how Team 2's Builder works: it needs a real git repo with a 'main'
branch, clones it into a throwaway workspace, and hands back a PATCH FILE and a
CHECK REPORT. The manager then applies the patch to its own clean clone for
testing and review.

The repo you give us is never modified: we copy it first.
"""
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
    # Bytes in and out, so Windows line endings (\r\n) in a patch survive untouched. core.autocrlf=false
    # stops git from "helpfully" rewriting them. Python's text mode would turn \r\n into \n and break patches.
    data = None if input_text is None else input_text.encode("utf-8")
    proc = subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=cwd, input=data,
                          capture_output=True, timeout=timeout)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace").strip() or f"git {' '.join(args)} failed")
    return proc.stdout.decode("utf-8", "replace")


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


def artifacts_dir_problem(artifacts_dir, repo_path):
    """TESTER_CONTRACT.md section 4: absolute, and never inside the repo workspace."""
    if not isinstance(artifacts_dir, str) or not artifacts_dir:
        return "artifacts_dir is missing"
    if not os.path.isabs(artifacts_dir):
        return "artifacts_dir must be an absolute path"
    folder, repo = os.path.realpath(artifacts_dir), os.path.realpath(repo_path)
    if folder == repo or folder.startswith(repo + os.sep):
        return "artifacts_dir must not be inside the repo"
    return None


def write_artifact(artifacts_dir, run_id, task_id, name, text):
    """Save <artifacts_dir>/<run_id>/<task_id>/<name>; return the uri relative to artifacts_dir."""
    destination = os.path.join(artifacts_dir, run_id, task_id, name)
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    with open(destination, "w", encoding="utf-8", newline="") as f:  # newline="": keep \r\n exactly
        f.write(text)
    return f"{run_id}/{task_id}/{name}"


def read_artifact(artifacts_dir, uri):
    """Read an artifact an agent says it wrote. The uri is relative to artifacts_dir.
    Tolerates a leading 'artifacts/' (the Builder doc's examples use it). Never escapes the folder."""
    root = os.path.realpath(artifacts_dir)
    candidates = [uri] + ([uri[len("artifacts/"):]] if uri.startswith("artifacts/") else [])
    for candidate in candidates:
        full = os.path.realpath(os.path.join(root, candidate))
        if not full.startswith(root + os.sep):
            raise RuntimeError(f"artifact path escapes artifacts_dir: {uri}")
        if os.path.isfile(full):
            with open(full, "r", encoding="utf-8", newline="") as f:
                return f.read()
    raise FileNotFoundError(f"artifact not found: {uri}")


def patch_paths(patch_text):
    """Which files does this patch touch?"""
    return sorted(set(re.findall(r"^diff --git a/\S+ b/(\S+)$", patch_text, re.MULTILINE)))


def apply_patch(workspace, patch_text):
    git(["apply", "--whitespace=nowarn", "-"], workspace, input_text=patch_text)


def commit_patch(repo, branch, base, patch_text, message, create_branch):
    """Apply a patch to the prepared repo and commit it. Never touches main."""
    if create_branch:
        git(["checkout", "-q", "-b", branch, base], repo)
    apply_patch(repo, patch_text)
    git(["add", "--all"], repo)
    git([*_COMMITTER, "commit", "-q", "-m", message], repo)
    return head_commit(repo)


def changed_since(repo, base):
    return [p for p in git(["diff", "--name-only", f"{base}..HEAD"], repo).splitlines() if p]


def diff_since(repo, base):
    return git(["diff", "--binary", f"{base}..HEAD"], repo)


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