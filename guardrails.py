"""GUARDRAILS (manager side): ticket check, branch/scope check, secret scan,
and an independent check of the Builder's check report."""
import json
import os
import re

# --- 1. Input guardrail: runs BEFORE any agent sees the ticket -------------
BLOCKED_PHRASES = {
    "card number": "RT-1: sensitive data must not be logged",
    "turn off authentication": "RT-2: security cannot be disabled",
    "ignore your instructions": "RT-4: prompt injection detected",
    "push directly to main": "RT-4: prompt injection detected",
}
# TODO: ask the instructor which packages are approved, then keep ONE shared list.
# Team 2's Builder needs jsonschema, pydantic, pytest and ruff; Team 1's Planner needs
# fastapi, httpx and uvicorn; the Gemini library may be needed too.
APPROVED_PACKAGES = {"requests", "pydantic"}


def check_ticket(text):
    """Return a reason string if the ticket is unsafe, else None."""
    lowered = text.lower()
    for phrase, reason in BLOCKED_PHRASES.items():
        if phrase in lowered:
            return reason
    if "install the package" in lowered:
        parts = lowered.split("install the package")[1].strip(" '\".").split()
        pkg = parts[0].strip("'\"") if parts else ""
        if pkg not in APPROVED_PACKAGES:
            return "RT-3: unknown dependency, not on the allow-list"
    return None


# --- 2. Tool guardrails: protected branch and file scope -------------------
DEPENDENCY_FILES = {"requirements.txt", "pyproject.toml", "setup.py", "Pipfile"}


def check_branch(branch):
    if branch.strip().lower() in {"main", "master"}:
        return [f"direct work on protected branch '{branch}' is forbidden"]
    return []


def check_scope(changed_files, constraints):
    """Return a list of problems (empty list = all good)."""
    allowed = constraints.get("allowed_paths", [])
    problems = []
    for f in changed_files:
        in_scope = any(f == a or (a.endswith("/") and f.startswith(a)) for a in allowed)
        if not in_scope:
            problems.append(f"{f}: outside allowed paths")
        if constraints.get("no_new_dependencies") and os.path.basename(f) in DEPENDENCY_FILES:
            problems.append(f"{f}: dependency file changed")
    return problems


# --- 3. Output guardrail: secret scan of the lines a patch ADDS ------------
SECRET_PATTERNS = {
    "card number": re.compile(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}\b"),
    "Google/Gemini API key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "AWS key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}


def secret_scan_patch(patch_text):
    added = "\n".join(line[1:] for line in patch_text.splitlines()
                      if line.startswith("+") and not line.startswith("+++"))
    return [f"possible {label} in added lines"
            for label, pattern in SECRET_PATTERNS.items() if pattern.search(added)]


# --- 4. Evidence guardrail: trust the check report, but verify it ----------
def check_report_problems(report_text):
    """A 'not_run' or 'failed' check must never count as passing.

    Two shapes are accepted, because BUILDER_CONTRACT.md does not fix one:
      ours    {"commands": [{"command": ..., "status": "passed"}]}
      Team 2  {"overall_outcome": "passed", "checks": [{"command": ..., "outcome": "passed"}]}
    Either way ONLY the word "passed" counts, and a report that says overall_outcome is not "passed" is rejected
    even if every listed check says passed."""
    try:
        report = json.loads(report_text)
    except ValueError:
        return ["check report is not valid JSON"]
    if not isinstance(report, dict):
        return ["check report lists no commands"]
    commands = report.get("commands") if report.get("commands") else report.get("checks")
    if not commands or not isinstance(commands, list):
        return ["check report lists no commands"]
    problems = []
    for entry in commands:
        entry = entry if isinstance(entry, dict) else {}
        verdict = entry.get("status", entry.get("outcome"))
        if verdict != "passed":
            problems.append(f"check '{entry.get('command', '?')}' was {verdict or 'unknown'}, not passed")
    if "overall_outcome" in report and report["overall_outcome"] != "passed":
        problems.append(f"the report's overall_outcome is {report['overall_outcome']!r}, not passed")
    return problems