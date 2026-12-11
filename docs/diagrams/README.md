# Diagrams

Source files are Mermaid (`.mmd`). No rendered images are committed; to get one, render a file:

    npx -p @mermaid-js/mermaid-cli mmdc -i docs/diagrams/state-machine.mmd -o docs/diagrams/state-machine.png -b white -s 2

Or paste a `.mmd` file into https://mermaid.live.

| File | Required diagram | What it shows |
|---|---|---|
| `dfd-level0.mmd` | DFD Level 0 (context) | The layer as one process, its external entities and the data in and out |
| `dfd-level1.mmd` | DFD Level 1 | Seven processes, five data stores, labelled flows. Balances with Level 0 |
| `architecture-capability-technology.mmd` | Capability and technology views | What we provide, and the file/tool that realises each capability |
| `sequence-np101.mmd` | Sequence of one ticket run | Both approval gates and the failure-and-retry path |
| `state-machine.mmd` | Orchestration state machine | States, retry limit, which states wait for a human |

Notation for the DFDs: rectangles are external entities, rounded boxes are numbered processes, cylinders are data
stores (D1 to D5), every arrow is labelled with the data that flows.

`tests/test_diagrams.py` checks that the state names, outcome names and retry limit in these diagrams match
`orchestrator.py`, and that Level 1 shows every external flow of Level 0. If you change the code, update the diagram.

Honest notes:
- Memory: run state lives in the running process (trace in the audit log); long-term project memory is `memory.py`
  (design in `docs/memory-design.md`, decision in ADR 0004). Shown in the DFD as D5 and in the sequence diagram.
- The output of a run is a reviewed branch and final diff in a sandbox copy, plus `pull_request.md` for a person to
  open the pull request; the manager does not open a GitHub pull request itself.
