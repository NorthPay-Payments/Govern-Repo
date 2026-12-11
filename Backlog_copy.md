# NorthPay – Sprint Backlog Chart
**Team 4: Orchestration and Governance**

## Sprint Overview Chart

| Sprint | Duration | Main Goal | What Went Well | What Didn't Go Well |
|---|---|---|---|---|
| Sprint 0 – Inception | Week 1 | Establish project goals, roles, repository, and requirements. | Clear project goals and organized repository setup. | Initial responsibilities and requirements needed clarification. |
| Sprint 1 – Design | Week 2 | Define architecture, agent responsibilities, and contracts. | Agent contracts and architecture became clearer. | Contract changes and dependencies caused delays. |
| Sprint 2 – Build Agents | Week 3 | Develop agent communication, integration, memory, and testing. | Tester integration and result routing progressed. | Agent compatibility issues required additional code changes. |
| Sprint 3 – Integrate | Week 4 | Connect agents through the orchestrator and implement approval workflows. | Orchestration, approval gates, and audit logging improved. | End-to-end testing exposed integration and debugging challenges. |
| Sprint 4 – Harden and Ship | Week 5 | Improve security, evaluation, documentation, and final demonstration. | Guardrails, evaluation, and documentation improved. | Limited time for final testing and documentation review. |

## Sprint Backlog Chart

| Sprint | Story ID | Task / User Story | Acceptance Criteria | Priority |
|---|---|---|---|---|
| **Sprint 0 – Week 1** | S0-01 | Define project requirements and Team 4 responsibilities. | Goals and responsibilities are documented. | High |
| Sprint 0 | S0-02 | Create initial repository structure. | Required folders and starter files are created. | High |
| Sprint 0 | S0-03 | Identify required agent roles. | Planner, Builder, Tester, and Orchestrator roles are defined. | High |
| Sprint 0 | S0-04 | Identify project risks and dependencies. | Risk register includes technical risks and mitigation strategies. | Medium |
| Sprint 0 | S0-05 | Draft initial agent contracts. | Inputs, outputs, and responsibilities are documented. | High |
| **Sprint 1 – Week 2** | S1-01 | Review and refine Builder Agent contract. | Builder inputs, outputs, artifacts, and errors are defined. | High |
| Sprint 1 | S1-02 | Review and refine Tester Agent contract. | Tester inputs, test results, and failure codes are defined. | High |
| Sprint 1 | S1-03 | Design orchestration workflow. | Workflow explains coordination between agents. | High |
| Sprint 1 | S1-04 | Define Manager configuration and communication. | Agent settings and communication requirements are documented. | High |
| Sprint 1 | S1-05 | Document architecture decisions. | Architecture diagrams and ADRs are prepared. | Medium |
| **Sprint 2 – Week 3** | S2-01 | Implement Manager communication with agents. | Manager sends requests and receives structured responses. | High |
| Sprint 2 | S2-02 | Integrate Tester Agent with Manager. | Manager invokes Tester and receives results. | High |
| Sprint 2 | S2-03 | Implement Tester result routing. | Defects return to Builder; other failures stop; clarification requests go to a human. | High |
| Sprint 2 | S2-04 | Implement project memory management. | Project context can be stored and retrieved. | Medium |
| Sprint 2 | S2-05 | Create mock agent contract tests. | Mock inputs and outputs are validated against contracts. | High |
| Sprint 2 | S2-06 | Validate agent artifact handling. | Agent outputs are saved in expected locations. | Medium |
| Sprint 2 | S2-07 | Test initial agent workflow. | Basic workflow executes and returns a structured result. | High |
| **Sprint 3 – Week 4** | S3-01 | Integrate Planner, Builder, and Tester through Manager. | Manager coordinates agents in the correct sequence. | High |
| Sprint 3 | S3-02 | Implement plan approval gate. | Human approval is required before building. | High |
| Sprint 3 | S3-03 | Implement merge approval gate. | Human approval is required before merge or PR progression. | High |
| Sprint 3 | S3-04 | Record human approval decisions. | Records include decision, person, timestamp, and reason where provided. | High |
| Sprint 3 | S3-05 | Implement audit logging. | Each run has a unique ID and agent steps are recorded. | High |
| Sprint 3 | S3-06 | Preserve execution history. | Audit records are append-only and history is retained. | High |
| Sprint 3 | S3-07 | Generate pull-request information. | Workflow prepares pull-request details for completed work. | Medium |
| Sprint 3 | S3-08 | Test NP-101 end-to-end workflow. | Workflow includes both approval gates and an audit trail. | High |
| Sprint 3 | S3-09 | Resolve integration defects. | Discovered issues are documented, fixed, and retested. | High |
| **Sprint 4 – Week 5** | S4-01 | Implement input and policy guardrails. | Inputs and agent actions are checked against safety rules. | High |
| Sprint 4 | S4-02 | Implement sandbox restrictions. | Execution is limited to approved operations and resources. | High |
| Sprint 4 | S4-03 | Enforce execution budgets and dependency restrictions. | Token/time budgets and dependency allow-lists are enforced. | High |
| Sprint 4 | S4-04 | Implement secret scanning. | Potential secrets in generated changes are detected. | High |
| Sprint 4 | S4-05 | Run golden-ticket and red-team evaluations. | Normal and adversarial test cases are executed and recorded. | High |
| Sprint 4 | S4-06 | Define and report quality metrics. | Evaluation reports include measurable quality and reliability results. | High |
| Sprint 4 | S4-07 | Make evaluation repeatable. | Evaluation scripts can be rerun with consistent inputs. | Medium |
| Sprint 4 | S4-08 | Complete documentation and AI usage report. | README, architecture documents, and AI report are updated. | High |
| Sprint 4 | S4-09 | Prepare final demonstration and presentation. | Demo shows workflow, approvals, guardrails, audit trail, and evaluation. | High |

## Sprint Deliverables Chart

| Sprint | Expected Deliverables |
|---|---|
| Sprint 0 – Week 1 | Project plan, backlog, repository skeleton, agent roles, risk register, draft contracts. |
| Sprint 1 – Week 2 | Architecture diagrams, refined agent contracts, Manager configuration, ADRs, orchestration workflow. |
| Sprint 2 – Week 3 | Agent communication, Tester integration, result routing, memory component, contract tests, Architecture Design Document. |
| Sprint 3 – Week 4 | Integrated workflow, approval gates, approval records, audit logging, PR workflow, NP-101 demonstration. |
| Sprint 4 – Week 5 | Guardrails, sandbox restrictions, evaluation results, quality metrics, documentation, AI Usage Log, final demo. |

## Definition of Done

| Requirement | Completion Criteria |
|---|---|
| Implementation | Task or documentation is completed. |
| Contract compliance | Work follows applicable agent contracts and requirements. |
| Testing | Relevant tests and verification steps are completed. |
| Defects | Identified defects are resolved or documented. |
| Version control | Changes are committed to the repository. |
| Documentation | Required documentation and audit records are updated. |

**Priority Legend:** High = required for core workflow; Medium = important supporting work; Low = optional enhancement.

**Note:** Each sprint represents one week. Sprint assignments and completion status should reflect actual team progress. Retrospective notes should be adjusted to match the team's experience.
