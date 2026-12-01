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

def make_result(task, status, outputs=None,errors=None,metrics=None):
    if status not in ALLOWED_STATUSES:
        raise ContractError(f"Invalid status: {status}")
    return{
        "contract_version": CONTRACT_VERSION,
        "run_id": task["run_id"],
        "agent": task["agent"],
        "status": status,
        "outputs": outputs or {},
        "errors": errors or [],
        "metrics": metrics or {}
    }

def validate_task(task):
    if not isinstance(task, dict):
        raise ContractError("Invalid task format")
    for key in ("contract_version", "run_id", "agent", , "inputs"):
        if key not in task:
            raise ContractError(f"task is missing '{key}'")
        if task["contract_version"] != CONTRACT_VERSION:
            raise ContractError(f"Incompatible contract version: {task['contract_version']}")
        if task["agent"] not in KNOWN_AGENTS:
            raise ContractError(f"Unknown agent: {task['agent']}")
        return True


def validate_result(result, task):
    if not isinstance(result, dict):
        raise ContractError("Invalid result format")
    for key in ("contract_version", "run_id", "agent", "status", "outputs", "errors",):
        if key not in result:
            raise ContractError(f"result is missing '{key}'")
    if result["contract_version"] != CONTRACT_VERSION:
        raise ContractError(f"Incompatible contract version: {result['contract_version']}")
    if result["agent"] != task["agent"]:
        raise ContractError(f"Agent mismatch: {result['agent']} != {task['agent']}")
    if result["status"] != task["status"]:
        raise ContractError(f"Status mismatch: {result['status']} != {task['status']}")
    if not isinstance(result["outputs"],dict):
        raise ContractError(f"Invalid outputs format: {result['outputs']}")
    if not isinstance(result["errors"], list):
        raise ContractError(f"Invalid errors format: {result['errors']}")
    return True