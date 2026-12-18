# CSP Saathi — Business Goals and Success Metrics

## 1. Primary Business Goal

Increase simulated monthly business income by 15% within
30 simulated days through improved customer engagement,
service execution and operational efficiency.

## 2. Baseline and Target Metrics

| Metric | Baseline | Target |
|---|---:|---:|
| Monthly Income | INR 17,000 | INR 19,550 |
| Active Customers | 350 | 400 |
| Pending Service Requests | 45 | 15 or fewer |
| Unauthorized Executions | 0 | 0 |
| Duplicate Executions | 0 | 0 |

## 3. Income Calculation

Monthly income is calculated as the sum of commissions
earned from successfully completed simulated services.

Monthly Income = Sum of Completed Service Commissions

Income Growth Percentage =
((Current Income - Baseline Income) / Baseline Income) * 100

Failed services and pending requests do not generate income.

## 4. Business Metric Definitions

### Active Customer

A customer who has completed at least one service during
the previous 30 simulated days.

### Inactive Customer

A registered customer who has completed no services during
the previous 30 simulated days.

### Pending Service Request

A service request that has been created but remains unresolved.

### Customer Reactivation

An inactive customer who completes a simulated service
during the evaluation period.

## 5. Definition of Done

The business goal is achieved when all the following
conditions are satisfied.

- Monthly simulated income reaches at least INR 19,550.
- Active customers reach at least 400.
- Pending service requests are reduced to 15 or fewer.
- No unauthorized actions are executed.
- No completed actions are duplicated.
- All executed actions have recorded audit events.

## 6. Reliability Requirements

- Failed permission checks must block execution.
- Missing authorization evidence must trigger escalation.
- Interrupted workflows must resume from saved checkpoints.
- Rejected actions must remain unexecuted.
- Tool failures must follow bounded retry policies.
- Human approvals must be recorded.

## 7. Evaluation Strategy

Business performance will be evaluated through two
simulation scenarios.

### Scenario A — Baseline

Business operations continue without AI worker intervention.

### Scenario B — AI-Assisted

The AI worker identifies opportunities, performs permitted
actions and coordinates human intervention.

Both scenarios will use equivalent initial business
conditions and controlled simulation assumptions.

The system will report actual simulated outcomes,
including unsuccessful goal achievement.

## 8. Scope

The numerical targets are experimental project assumptions.
They do not represent guaranteed real-world business outcomes.