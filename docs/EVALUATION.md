# CSP Saathi | Evaluation

**The assisted scenario met the service backlog goal in all 100 paired simulations. It missed the income and active customer goals in every run.** The simulation assumes extra review capacity and higher recovery rates. Real business impact remains unmeasured.

[Project overview](../README.md) · [Architecture and approval flow](ARCHITECTURE.md) · [Paired results](../evaluation/seed_results.csv)

## 1. What changes in the 30-day simulation?

Both scenarios start with ₹17,000 in monthly commission, 350 active customers and 45 unresolved requests. They replay the same synthetic service history over 30 days. A seed fixes the random draws so that each pair faces the same opportunities.

| Assumption | Control | Assisted with all three reviews |
|---|---:|---:|
| A failed service recovers | 10% | 30% |
| An eligible customer returns for a completed service | 10% | 35% |
| Daily request processing slots | 1 | 2 |
| Chance of resolution evidence per slot | 65% | 65% |

Eligible customers were previously active, inactive in the reference period and had granted follow-up consent. Only completed services earn commission. Closing a request earns no commission. Ten escalated requests stay in the human queue. No new requests arrive.

### Dashboard example · seed 71

| Day 30 metric | Control | Assisted | Difference | Goal | Assisted result |
|---|---:|---:|---:|---:|---|
| Monthly commission | ₹17,068 | ₹17,256 | +₹188 | ≥ ₹19,550 | ₹2,294 short |
| Active customers | 357 | 376 | +19 | ≥ 400 | 24 short |
| Unresolved requests | 27 | 10 | 17 fewer | ≤ 15 | Met |

The dashboard compares the two day 30 scenarios. Subtracting ₹17,068 from ₹17,256 gives **₹188**. Comparing the assisted result with the historical ₹17,000 baseline would answer a different question.

The next priority is monthly income. Its relative shortfall is 11.73% (₹2,294 ÷ ₹19,550), compared with 6% for active customers (24 ÷ 400). This recommendation applies to the simulated outcome. The original dashboard readings stay unchanged.

### Sensitivity across seeds 0–99

| Day 30 metric | Control mean | Assisted mean | Assisted runs meeting goal |
|---|---:|---:|---:|
| Monthly commission | ₹17,101.73 | ₹17,334.13 | 0/100 |
| Active customers | 359.29 | 381.62 | 0/100 |
| Unresolved requests | 25.61 | 10.15 | 100/100 |

The paired income difference averaged **₹232.40**, with a median of ₹225 and a range of ₹108 to ₹410. The average assisted income still fell ₹2,215.87 short of the target.

The sweep varies randomness while holding assumptions fixed. Doubling queue capacity helps explain the backlog result. The next experiment should hold staff capacity equal, introduce incoming requests and vary one assumption at a time. A field trial would also need to measure staff cost and actual customer outcomes.

## 2. Does the local model improve question classification?

The benchmark uses 15 fixed synthetic questions, three each for priority, income, customers, requests and unknown topics. It compares raw predictions against expected labels before fallback. The recorded Windows run made one pass.

| Method | Correct | Accuracy | Errors | Median successful latency |
|---|---:|---:|---:|---:|
| Python rules | 11/15 | 73.33% | 0 | 0.0175 ms |
| Ollama with Qwen2.5 1.5B | 11/15 | 73.33% | 0 | 1,103.6031 ms |

Both methods missed four classifications. Zero errors means the calls completed. It does not mean every answer was correct. The latency median includes incorrect predictions when the call completed successfully. Model timing includes the local HTTP call and depends on hardware and model loading.

The rules returned `unknown` for “How much did we earn?” despite recognizing “What is my monthly income?” A useful follow-up is to evaluate unseen paraphrases. Equal aggregate scores alone cannot tell us whether the methods missed the same questions.

**Design choice.** Keep rules as the default and local Qwen as an optional topic suggestion. Python computes goal priorities. Human approval controls simulation. The benchmark measures intent classification only. Neither method incurred a paid inference API call in this run. Local compute, setup time and electricity were unmeasured.

## 3. Can the operator trust the workflow?

| Check | Observed or tested behavior |
|---|---|
| Pending or rejected review | Simulation stays blocked. A direct request for the rejected run returned HTTP 409. |
| Changed plan or policy evidence | The API blocks simulation when the approval or evidence no longer matches. |
| Approved plan | Approval records permission. Execution requires a separate request. |
| Replay | The audit log showed three SIMULATED results followed by three REUSED outcomes. The run retained three saved results. |
| Uncertain execution | The API avoids an automatic retry. The operator can inspect the audit history. |
| Missing audit evidence | The impact calculation refuses an incomplete run. |

The recorded suite passed **276 tests and 6 subtests**. The browser check passed five groups covering selected values across 12 pages, including two saved progress rows. Some tests isolate components with mocks. The browser check reads an existing simulation and blocks workflow writes. These checks cover specific behaviors and leave production readiness and real-world effectiveness open.

### Saved execution outputs

A separate browser check on run `a6db6417` matched five pending requests, five inactive customers and five service rows to the API. It verified that ₹17,000 minus ₹21,000 equals −₹4,000. The largest single decline was ₹1,400 for Money Transfer Assistance, where completed services fell from 735 to 595. These historical figures do not measure the effect of assistance.

The nine service income tests cover the saved example, gains offsetting declines, older runs, missing periods, no declines, one-paisa precision, completed commissions, invalid approvals and replay.

## 4. Reproduce the results

Use the [README setup](../README.md#run-locally) first. Run these commands in PowerShell from the project root with the virtual environment active.

**Saved simulation.** Choose a simulated run with all three reviews. Copy its full UUID from the audit log.

```powershell
$runId = Read-Host "Full simulated run ID"
python -m evaluation.impact --run-id $runId --seed 71
```

**Sensitivity and classification.** The sweep prints CSV for hypothetical scenarios with all review effects. It does not require an approved run or change business records.

```powershell
python -m evaluation.sweep
python -m evaluation.benchmark
```

For the optional local comparison, start Ollama with `qwen2.5:1.5b` available. This command prints the comparison without replacing the saved dashboard report.

```powershell
python -m evaluation.benchmark --local
```

**Regression and browser checks.** Keep Studio running on port 8001 for the browser check. Use a simulated run with all three nonempty saved reports, Chrome, Playwright and a saved benchmark report.

```powershell
python -m pytest tests -q --tb=line
$runPrefix = Read-Host "First eight characters of the simulated run ID"
python verify_dashboard.py $runPrefix
python verify_execution.py $runPrefix
```

The [reference trace](../traces/reference_run.json) is a separate synthetic example with mocked choices. It illustrates control flow. The figures above come from the paired CSV and recorded local runs.

## Contribution

Prachi Singh ran the Windows integration checks and assembled the prototype. ChatGPT assisted with design, code and test generation, debugging, simulation assumptions and documentation.
