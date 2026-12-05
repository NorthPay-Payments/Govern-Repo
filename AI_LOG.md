# AI Usage Log – Team 4: Orchestration and Governance

This file records AI assistance used during the NorthPay project. Entries are added as work progresses and distinguish AI used as a development tool from AI used inside the running agent system.

## Entry 1 – Project Planning

| Field | Stanley Lin |
|---|---|
| Entry # / date | 1 / Nov 27, 2026 |
| Tool, model, mode | ChatGPT – conversational assistance |
| Slice | Project Planning |
| Development stage | Project planning |
| Prompt (verbatim or summarized) | Help me understand the AI-Assisted Development Report and AI usage log requirements for CSCI-665 Team 4. |
| What the AI produced | An explanation of the assignment requirements and Team 4 responsibilities. |
| What I verified | Compared the explanation with the instructor's assignment instructions. |
| What I changed and why | Nothing |
| Outcome | Accepted |

## Entry 2 – Agent Configuration Alignment

| Field | Stanley Lin |
|---|---|
| Entry # / date | 2 / Dec 1, 2026 |
| Tool, model, mode | ChatGPT – conversational assistance |
| Slice | Agent Configuration Alignment |
| Development stage | Building the orchestration layer |
| Prompt (verbatim or summarized) | Used AI assistance to adjust the agent configuration so it would better align with the way the other teams were building their agents. |
| What the AI produced | Assistance with reconfiguring the existing setup to improve compatibility with the other teams' agent implementations. |
| What I verified | Reviewed the updated configuration to confirm it better aligned with the other teams' approaches. |
| What I changed and why | Updated the configuration to improve consistency and compatibility across the teams' agent implementations. |
| Outcome | Modified |

## Entry 3 – Builder Contract Review

| Field | Stanley Lin |
|---|---|
| Entry # / date | 3 / Dec 2, 2026 |
| Tool, model, mode | ChatGPT – conversational assistance |
| Slice | Builder Contract Review |
| Development stage | Design and architecture |
| Prompt (verbatim or summarized) | Another team provided the Builder Agent Interface Contract Version 0.1. Explain the document, summarize its main requirements, and help us understand how it relates to our Team 4 responsibilities. |
| What the AI produced | A summary of the Builder Agent's responsibilities, input and output requirements, validation rules, human approval requirements, sandbox restrictions, and unresolved contract decisions. |
| What I verified | Compared the AI explanation with the original Builder Agent Interface Contract Version 0.1 provided by the other team. |
| What I changed and why | No changes were made to the original contract. Used AI to help understand the document and identify requirements relevant to Team 4. |
| Outcome | Accepted |

## Entry 4 – Tester Contract and Manager Integration

| Field | Stanley Lin |
|---|---|
| Entry # / date | 4 / Dec 5, 2026 |
| Tool, model, mode | ChatGPT – conversational assistance |
| Slice | Tester Agent Integration |
| Development stage | Building the orchestration layer |
| Prompt (verbatim or summarized) | Used AI assistance to modify code so the Manager could follow the Tester Agent Contract in the same way it follows the Builder Agent Contract. |
| What the AI produced | Code modifications to support the Tester integration and requested configuration changes, including an artifacts directory for reports, committing generated tests after successful runs, and increasing the Tester execution budget to 20,000 tokens and 120 seconds. |
| What I verified | Reviewed the code modifications against the Tester team's three requested changes. |
| What I changed and why | Modified the code to improve Manager compatibility with the Tester workflow and support its requested execution settings. |
| Outcome | Modified |

## Entry 5 – Tester Result Routing Logic

| Field | Stanley Lin |
|---|---|
| Entry # / date | 5 / Dec 5, 2026 |
| Tool, model, mode | ChatGPT – conversational assistance |
| Slice | Tester Result Routing |
| Development stage | Building the orchestration layer |
| Prompt (verbatim or summarized) | Used AI assistance to codify the Tester result-routing requirements into the Manager's code so different Tester outcomes would be handled appropriately. |
| What the AI produced | Code assistance for implementing routing rules: `failed` with `defects_found` sends defects back to the Builder; `failed` with other error codes stops the run; and `needs_clarification` routes the result to a human for review. |
| What I verified | Reviewed the routing logic against the requested Tester result-handling rules. |
| What I changed and why | Updated the Manager's routing logic to prevent unnecessary Builder retries when the Tester itself fails or returns an inconclusive result. |
| Outcome | Modified |

---

## Future Entries

Add each new entry below as actual AI-assisted work occurs. Do not create entries for work that has not happened.
