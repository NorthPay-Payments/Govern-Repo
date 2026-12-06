"""Regenerate tests/frozen/tester_contract.json from contract.tester_contract_surface().

Run ONLY for the freeze itself or for a change approved through an RFC and an ADR on both sides
(Team 3 and Team 4). Put the RFC and ADR links in the same pull request.
    python -m tests.update_frozen_snapshot
"""
import json
import os

import contract

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frozen", "tester_contract.json")

if __name__ == "__main__":
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(contract.tester_contract_surface(), f, indent=2, sort_keys=True)
        f.write("\n")
    print(f"wrote {PATH}")
