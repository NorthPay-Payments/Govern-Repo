"""PLANNER AGENT (Team 1's job). Fake version: returns a canned plan.
Signature is run(task, repo_path, config); the real Planner may read the repo (read-only)."""
import time
from contract import make_result, validate_task


def run(task, repo_path, config):
    started = time.time()
    validate_task(task)
    task_spec = {
        "id": task["inputs"]["ticket_id"],
        "title": "Add partial refunds",
        "acceptance": [
            "WHEN a refund exceeds the refundable balance THE SYSTEM SHALL return 422",
            "WHEN a refund is within the refundable balance THE SYSTEM SHALL record it",
        ],
    }
    return make_result(
        task, "succeeded",
        outputs={"plan": ["Add refunds table",
                          "Add POST /payments/{id}/refunds",
                          "Reject refund > captured amount"],
                 "task_spec": task_spec,
                 "open_questions": ["Are refunds allowed after 90 days?"]},
        metrics={"iterations": 1, "tokens": 0, "seconds": round(time.time() - started, 2)})