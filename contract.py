ALLOWED_STATUSES = {"succeeded","failed","needs_clarification","blocked_by_guardrail"}

def make_task(run_id, agent, ticket_id, attempt=1, inputs=None):
    return{
        "contract_version": "1.0",
        "run_id": run_id,
        "agent": agent,
        "attempt": attempt,
        "inputs": {"ticket_id": ticket_id, **(inputs or {})},
    }

def make_result(task, status, outputs=None,errors=None):
    assert status in ALLOWED_STATUSES, f"Invalid status: {status}"
    return{
        "contract_version": "1.0",
        "run_id": task["run_id"],
        "agent": task["agent"],
        "status": status,
        "outputs": outputs or {},
        "errors": errors or [],
    }