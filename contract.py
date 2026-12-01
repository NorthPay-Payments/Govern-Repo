CONTRACT_VERSION = "1.0"
ALLOWED_STATUSES = {"succeeded","failed","needs_clarification","blocked_by_guardrail"}
KNOWN_AGENTS = {"planner","builder","tester"}

class ContractError(Exception):
    """Error raised when a contract violation is detected."""
    
def make_task(run_id, agent, ticket_id, attempt=1, inputs=None, constraints=None, budget = None):

    return{
        "contract_version": CONTRACT_VERSION,
        "run_id": run_id,
        "task_id":f"{run_id}-{agent}-{attempt}",
        "agent": agent,
        "attempt": attempt,
        "inputs": {"ticket_id": ticket_id, **(inputs or {})},
        "constraints": constraints or {},
        "budget": budget or{},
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