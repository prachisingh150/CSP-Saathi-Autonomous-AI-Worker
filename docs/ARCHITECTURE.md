# CSP Saathi | How the prototype works

CSP Saathi helps a customer service point operator decide what to review first. It compares commission income, active customers and unresolved requests with business goals. The operator controls whether a proposed plan can be simulated. All business data in this demo is synthetic.

## One example to explain the decision

| Metric | Current | Goal | Gap | Gap divided by goal |
|---|---:|---:|---:|---:|
| Monthly income | ₹17,000 | At least ₹19,550 | ₹2,550 | 13.04% |
| Active customers | 350 | At least 400 | 50 | 12.50% |
| Unresolved requests | 45 | At most 15 | 30 | 200.00% |

The dashboard highlights unresolved requests because 30 divided by 15 is the largest relative gap. The metric is 200% **over** the limit. The planner proposes a review for every missed goal. The highlighted priority and the list of proposed tasks serve different purposes.

## Data and inference paths

```mermaid
flowchart TD
    UI["Studio"] --> API["FastAPI"]
    API --> P["LangGraph planning"]
    P --> T["MCP summary tools"]
    T --> DB[("PostgreSQL")]
    P --> V["Policy checks"]
    V --> C["ChromaDB passages and SOP sources"]
    API --> Q["Ask Saathi"]
    Q --> R["Python rules"]
    Q --> L["Optional local Qwen for intent"]
    API --> H["Review and simulation"]
    H --> DB
```

Only the review and simulation path can authorize and record a simulated action. Intent classification has no approval authority.

## From a click to a saved result

```mermaid
flowchart TD
    A["Create plan"] --> B["LangGraph diagnosis via MCP"]
    B --> C{"Any goal missed?"}
    C -->|No| D["Finish without a review"]
    C -->|Yes| E["Propose internal tasks"]
    E --> F{"Policy evidence valid?"}
    F -->|No| G["Block the plan"]
    F -->|Yes| H["Save pending plan in PostgreSQL"]
    H --> I{"Human decision"}
    I -->|Reject| J["Close without execution"]
    I -->|Approve| K["Wait for Run simulation"]
    K --> L{"Plan unchanged and valid?"}
    L -->|No| M["Stop and review"]
    L -->|Yes| N["Save or reuse simulated results"]
    N --> S["PostgreSQL · request, customer and income snapshots"]
    N --> O["Record attempt in audit log"]
```

### Saved outputs in the run detail API

| GET /runs/{rid} field | PostgreSQL table | Contents |
|---|---|---|
| `worklist` | `backlog_worklists` | Up to five pending requests, earliest due first |
| `customer_worklist` | `reactivation_worklists` | Up to five inactive customers for policy review |
| `service_income_review` | `service_income_reviews` | P2 and P3 completed services, commissions and net change |

A replay preserves the original snapshot. A rejected or changed review, a different decision or a missing snapshot can leave a field null. A missing snapshot is different from a saved empty list.

The planning graph ends after its policy check or when there is no work. Studio saves a pending review and handles the decision and simulation in separate HTTP requests. Leaving the page before deciding keeps the plan pending.

## Where the dashboard gets its data

| Page | API | What happens |
|---|---|---|
| Overview and Goal gaps | `GET /dashboard` | FastAPI calls the aggregate tools directly. The evaluator computes gaps and Python rules select the focus. |
| Income | `GET /income-growth` | PostgreSQL analytics supply three periods of completed-service commission and the income target. |
| Customers and Requests | `GET /customers`, `GET /requests` | The API returns aggregate counts. Overdue requests are already included in the pending count. |
| AI Worker | `POST /runs`, `GET /runs` | The worker collects summaries through MCP and proposes reviews. The dropdown lists recent runs. |
| Human review | `GET /runs/{rid}`, `POST /runs/{rid}/decision` | Studio displays policy evidence and checks the selected revision before recording the decision. |
| Execution and Audit log | `POST /runs/{rid}/simulate`, `GET /runs/{rid}` | The executor checks approval again. A replay can reuse a saved result and record another attempt. |
| Progress | `GET /progress`, `GET /runs/{rid}/impact` | Saved observations and a 30-day what-if comparison are separate data sources. |
| Ask Saathi | `POST /assistant` | Rules answer business questions. Optional local Qwen can suggest the topic. This endpoint cannot approve a plan. |
| Walkthrough | `GET /benchmark` | The guide is static text. Its benchmark panel reads saved evaluation results. |

## Code map

- `frontend/saathi.html` renders the dashboard. `frontend/studio.py` serves the UI at `/studio` and adds workflow routes to the FastAPI app in `api/server.py`.
- `workflows/business_graph.py` connects diagnosis, planning and policy validation. `agents/policy_agent.py` loads required policy passages from ChromaDB by ID and validates them against source records.
- `agents/human_review.py` saves the plan. `agents/executor.py` checks the approved snapshot and uses a per-action key to avoid duplicate results. PostgreSQL keeps reviews, simulation history and execution attempts separately.
- `agents/evaluator.py` computes the gaps. `inference/brief.py` ranks them. `evaluation/impact.py` compares two scenarios with the same starting data and random seed.

## What the demo establishes

For seed 71, monthly commission was ₹17,068 in the control scenario and ₹17,256 with assumed assistance. The simulated difference was **₹188**. The assisted scenario met the request goal with 10 unresolved requests. Income and active customers remained below target. No money moved and no customers were contacted. The experiment does not measure real business impact.

The saved 15-question intent benchmark recorded 11 correct answers for both Python rules and local Qwen. This small test measures topic classification only. It does not establish the accuracy of the whole workflow.

## Interview demo in 45 seconds

> I start with 45 pending requests against a limit of 15. That is the largest relative gap, so Saathi highlights it. When I create a plan, the worker reads business summaries, proposes reviews and checks the policy evidence. I can reject the plan or approve this exact version. I still need to start the simulation separately. In the audit log, a second attempt marked REUSED shows that the executor found an existing result. Finally, the Progress page compares two synthetic scenarios. The ₹188 difference depends on our assumptions, so I would validate it with real observations before claiming a business benefit.

