"""BUILDER ADAPTER (manager side). Lets the manager talk to Team 2's REAL Builder without asking them to change.

Team 2's Builder is a class:   BuilderAgent(llm_client, repo_path).run(task_envelope) -> ResultEnvelope (a dataclass)
The manager calls agents as:    run(task, repo_path, config) -> result (a dict)

What this adapter does, on our side only:
  * checks the trusted things first (recorded plan approval, artifacts_dir outside the repo), like our stand-in
  * gives their agent a THROWAWAY COPY of the repo, because it writes `sandbox_runs/` into the folder it is given
  * turns their result into our standard result:
        errors  ["text"]            -> [{"code", "message"}]   (their errors are plain strings)
        artifact type "patch"       -> "diff", copied into artifacts_dir
        no check_report             -> WE rerun the trusted check commands on the patch and write the report,
                                       so "succeeded" is never taken on faith
        needs_clarification / failed without an error -> an error is added so the result explains itself
  * keeps their full original result as an artifact ("builder_native_result"-style file) so nothing is lost

`make_agent(repo_copy, check_commands)` builds their agent. The default builds the real one from the installed
package `builder_agent`, with its deterministic MOCK model client (their live clients are not configured yet).
"""
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import time

import sandbox
from contract import (ARTIFACT_CHECK_REPORT, ARTIFACT_DIFF, ContractError, make_error, make_result,
                      validate_task)

PATCH_TYPES = {"patch", "diff"}


def _remove_tree(path):
    """Delete ONLY this folder. (sandbox.destroy_workspace deletes the PARENT of what it is given: right for
    clone_workspace() results, which live in their own temp folder, wrong for a folder we made ourselves.)
    Git marks some files read-only, which Windows refuses to delete, so clear that flag and retry."""
    import stat

    def clear_and_retry(function, target, _error):
        try:
            os.chmod(target, stat.S_IWRITE)
            function(target)
        except OSError:
            pass
    try:
        shutil.rmtree(path, onexc=clear_and_retry)      # Python 3.12+
    except TypeError:
        shutil.rmtree(path, onerror=clear_and_retry)    # older Pythons


def to_native_approval(task, approval):
    """Our recorded human approval -> the approval section Team 2's Builder wants (see their approval.py)."""
    return {"human_plan_approval": {
        "approved": approval["approved"] is True,
        "approved_by": str(approval.get("approved_by") or "unknown"),
        "approved_at": str(approval.get("approved_at") or ""),
        "plan_id": str(task["run_id"]),
        "approved_ticket_ids": [str(task["inputs"]["ticket_id"])]}}


class BuilderSetupError(Exception):
    """The Builder's model could not be set up (a missing key, SDK or a typo in the setting)."""


def pick_llm_client(environ=None):
    """Their model client: the deterministic MOCK by default, or their live Gemini client when asked.

    NORTHPAY_BUILDER_LLM=gemini uses Team 2's own GeminiLLMClient and reads the key and model the way their README
    says (GEMINI_API_KEY, GEMINI_MODEL). The key is only ever read from the environment: never from a file."""
    environ = os.environ if environ is None else environ
    mode = (environ.get("NORTHPAY_BUILDER_LLM") or "mock").strip().lower()
    if mode == "mock":
        from builder_agent.llm_client import MockLLMClient
        return MockLLMClient()
    if mode != "gemini":
        raise BuilderSetupError(f"NORTHPAY_BUILDER_LLM must be 'mock' or 'gemini', not {mode!r}")
    from builder_agent.llm_client import GeminiLLMClient
    key = (environ.get("GEMINI_API_KEY") or environ.get("LLM_API_KEY") or "").strip()
    model = (environ.get("GEMINI_MODEL") or environ.get("PRIMARY_MODEL") or "gemini-4-neon").strip()
    try:
        return GeminiLLMClient(api_key=key, model=model)
    except (ValueError, RuntimeError) as e:
        raise BuilderSetupError(str(e)) from None


def default_agent_factory(repo_copy, check_commands, native_approval=None):
    """Build Team 2's real agent. Raises ImportError (with install help) if the package is missing."""
    from builder_agent.agent import BuilderAgent
    from builder_agent.approval import parse_approval_context
    from builder_agent.llm_client import MockLLMClient
    context = parse_approval_context(native_approval) if native_approval else None
    llm_client = pick_llm_client()
    argv = [shlex.split(c) for c in check_commands]
    argv = [[sys.executable if part == "python" else part for part in command] for command in argv]
    lint = (sys.executable, "-c", "pass")  # our trusted check commands already cover linting and tests
    tests = tuple(argv[0]) if argv else (sys.executable, "-m", "unittest", "discover", "-s", "tests")
    return BuilderAgent(llm_client, repo_path=repo_copy, lint_command=lint, test_command=tests,
                        approval_context=context)


def _to_dict(native):
    """Their ResultEnvelope dataclass (or an already-built dict) -> a plain dict."""
    if isinstance(native, dict):
        return native
    from dataclasses import asdict, is_dataclass
    if is_dataclass(native):
        return asdict(native)
    raise ContractError("the Builder's answer is neither a result envelope nor a dict")


def _error(item, default_code):
    if isinstance(item, dict):
        return make_error(str(item.get("code") or default_code).lower(), str(item.get("message") or ""))
    text = str(item).strip()
    match = re.match(r"^([A-Za-z][A-Za-z0-9_]*):\s+(.*)$", text, re.DOTALL)  # an old "CODE: message" string
    if match and match.group(1).isupper():
        return make_error(match.group(1).lower(), match.group(2))
    return make_error(default_code, text[:1500] or default_code)


DEFAULT_CODES = {"failed": "builder_failed", "blocked_by_guardrail": "builder_guardrail",
                 "needs_clarification": "needs_clarification", "succeeded": "builder_error"}


def from_native_result(native, task, config, repo_copy, original_repo, native_artifacts_base):
    """Their result -> our result. Writes the artifacts our manager reads."""
    native = _to_dict(native)
    for key in ("run_id", "task_id", "status"):
        if key not in native:
            raise ContractError(f"the Builder's answer is missing '{key}'")
    if native["run_id"] != task["run_id"] or native["task_id"] != task["task_id"]:
        raise ContractError("the Builder's answer belongs to a different run or task")
    status = native["status"]
    outputs = {**(native.get("outputs") or {})}
    errors = [_error(e, DEFAULT_CODES.get(status, "builder_error")) for e in native.get("errors") or []]
    metrics = {k: v for k, v in (native.get("metrics") or {}).items() if k in ("iterations", "tokens", "seconds")}
    artifacts_dir = config["artifacts_dir"]
    artifacts = []

    patch_text = None
    for artifact in native.get("artifacts") or []:
        if artifact.get("type") in PATCH_TYPES:
            patch_path = os.path.join(native_artifacts_base, artifact["uri"])
            real, base = os.path.realpath(patch_path), os.path.realpath(native_artifacts_base)
            if not real.startswith(base + os.sep):
                raise ContractError("the Builder's patch path escapes its own folder")
            with open(real, "r", encoding="utf-8", newline="") as f:
                patch_text = f.read()
    if patch_text is not None:
        uri = sandbox.write_artifact(artifacts_dir, task["run_id"], task["task_id"], "patch.diff", patch_text)
        artifacts.append({"type": ARTIFACT_DIFF, "uri": uri})

    if status == "succeeded":
        if patch_text is None:
            return make_result(task, "failed", {"summary": "The Builder said succeeded but gave no patch."},
                               [make_error("no_patch", "A succeeded Builder result must come with a patch.")],
                               metrics=metrics)
        if not patch_text.strip():
            return make_result(task, "failed",
                               {"summary": "The Builder said succeeded, but its patch file is empty."},
                               [make_error("empty_patch", "patch.diff is 0 bytes, so there is nothing to apply. "
                                           "(Known Team 2 issue: the patch is exported before the commit, and "
                                           "`git diff base...HEAD` only shows commits.)")], artifacts, metrics)
        report = _rerun_checks(task, config, original_repo, patch_text)
        uri = sandbox.write_artifact(artifacts_dir, task["run_id"], task["task_id"], "checks.json",
                                     json.dumps(report, indent=2))
        artifacts.append({"type": ARTIFACT_CHECK_REPORT, "uri": uri})
        failed = [c for c in report["commands"] if c["status"] != "passed"]
        if failed:
            return make_result(task, "failed",
                               {"summary": "The Builder said succeeded, but the manager's own check run failed."},
                               [make_error("checks_failed", f"check '{c['command']}' failed when the manager reran it")
                                for c in failed], artifacts, metrics)
        # THEIR commit is inside their throwaway clone; the manager makes the real commit. Keep it for the log.
        return make_result(task, "succeeded", outputs, [], artifacts, metrics)

    if not errors:  # every non-succeeded result must explain itself (our contract)
        errors = [make_error(DEFAULT_CODES.get(status, "builder_error"), outputs.get("summary") or status)]
    outputs["commit"] = None
    return make_result(task, status, outputs, errors, artifacts, metrics)


def _rerun_checks(task, config, original_repo, patch_text):
    """Apply the patch to a clean clone and run OUR trusted check commands. This is the check report."""
    clean = sandbox.clone_workspace(original_repo)
    try:
        sandbox.apply_patch(clean, patch_text)
        return {"source": "manager rerun of check_commands on the Builder's patch",
                "commands": [sandbox.run_command(c, clean) for c in config.get("check_commands") or []]
                or [{"command": "(none configured)", "status": "not_run", "exit_code": None, "log": ""}]}
    except RuntimeError as e:
        return {"source": "manager rerun of check_commands on the Builder's patch",
                "commands": [{"command": "git apply", "status": "failed", "exit_code": None, "log": str(e)[:500]}]}
    finally:
        sandbox.destroy_workspace(clean)


def ignore_bytecode(repo_copy):
    """Make git ignore Python's compiled files, in OUR throwaway clone only.

    Team 2's sandbox clones the repo again and runs the tests with a cleaned environment that drops
    PYTHONDONTWRITEBYTECODE, so Python writes __pycache__/*.pyc there, and their own path guardrail then flags it
    as a modified path outside allowed_paths. A .gitignore committed here is inherited by their clone, and it is
    not part of their patch (the patch is measured against this commit). The real repo is never touched."""
    path = os.path.join(repo_copy, ".gitignore")
    old = b""
    if os.path.exists(path):
        with open(path, "rb") as f:
            old = f.read()
    lines = {line.strip() for line in old.decode("utf-8", "replace").splitlines()}
    wanted = [rule for rule in ("__pycache__/", "*.pyc") if rule not in lines]
    if not wanted:
        return
    sep = b"" if not old or old.endswith(b"\n") else b"\n"
    with open(path, "wb") as f:
        f.write(old + sep + "".join(rule + "\n" for rule in wanted).encode("utf-8"))
    sandbox.git(["add", ".gitignore"], repo_copy)
    sandbox.git(["-c", "user.name=manager", "-c", "user.email=manager@invalid",
                 "commit", "-q", "-m", "ignore compiled python files (manager's throwaway copy)"], repo_copy)


def to_native_task(task):
    """A private copy of our task, in the shape Team 2's schema wants.

    Their task-envelope schema requires task_spec.description; our contract's task_spec has only id, title and
    acceptance. We add a description built from those (our contract and the other teams stay unchanged)."""
    native = json.loads(json.dumps(task))
    spec = native["inputs"]["task_spec"]
    if not str(spec.get("description") or "").strip():
        criteria = "; ".join(str(a) for a in spec.get("acceptance") or [])
        spec["description"] = f"{spec['title']}. Acceptance: {criteria}" if criteria else str(spec["title"])
    return native


class BuilderAdapter:
    def __init__(self, make_agent=default_agent_factory):
        self.make_agent = make_agent

    def run(self, task, repo_path, config):
        started = time.time()
        validate_task(task)
        config = config or {}

        def stop(status, code, message):
            return make_result(task, status, {"summary": "Stopped before changing anything."},
                               [make_error(code, message)],
                               metrics={"seconds": round(time.time() - started, 2)})

        approval = config.get("approval")
        if (not approval or approval.get("run_id") != task["run_id"] or approval.get("approved") is not True):
            return stop("blocked_by_guardrail", "approval_missing", "No recorded human plan approval for this run.")
        problem = sandbox.artifacts_dir_problem(config.get("artifacts_dir"), repo_path)
        if problem:
            return stop("failed", "artifacts_dir_invalid", problem)
        if not config.get("check_commands"):
            return stop("failed", "no_checks_configured", "Refusing to report success without running any checks.")

        # Their agent writes into the folder it is given, so hand it a throwaway copy.
        scratch = tempfile.mkdtemp(prefix="builder_adapter_")
        try:
            repo_copy = os.path.join(scratch, "repo")
            sandbox.git(["clone", "-q", "--no-hardlinks", repo_path, repo_copy], scratch)
            ignore_bytecode(repo_copy)
            try:
                agent = self.make_agent(repo_copy, config["check_commands"], to_native_approval(task, approval))
            except BuilderSetupError as e:
                return stop("failed", "builder_not_configured", str(e))
            except ValueError as e:
                return stop("blocked_by_guardrail", "approval_not_accepted",
                            f"Team 2's Builder did not accept our approval record: {e}")
            except ImportError as e:
                return stop("failed", "builder_not_installed",
                            f"Team 2's package could not be imported: {e}")
            # Their agent runs the tests inside its clone; without this, Python leaves __pycache__ files there and
            # their own path guardrail then flags them as "modified paths".
            saved_flag = os.environ.get("PYTHONDONTWRITEBYTECODE")
            os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
            try:
                native = agent.run(to_native_task(task))  # their agent gets its own copy of the task
            finally:
                if saved_flag is None:
                    os.environ.pop("PYTHONDONTWRITEBYTECODE", None)
                else:
                    os.environ["PYTHONDONTWRITEBYTECODE"] = saved_flag
            return from_native_result(native, task, config, repo_copy, repo_path, repo_copy)
        except ContractError as e:
            return stop("failed", "builder_bad_result", str(e))
        finally:
            _remove_tree(scratch)