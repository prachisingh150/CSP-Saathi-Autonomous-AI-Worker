# CSP Saathi

**An AI business growth worker for Customer Service Point operators**

A CSP operator starts the month with falling commission income, fewer active customers than planned and a growing service backlog. Which problem deserves attention first?

Saathi compares each gap with its target, proposes internal reviews and shows the policies behind the plan. The operator can approve or reject it. A separate simulation records what the worker would do, and an audit log shows what happened on each attempt.

**Demo scope** · Local prototype using synthetic data. It sends no customer messages, moves no money and makes no changes to recorded business metrics.

[Run locally](#run-locally) · [Demo walkthrough](#demo-walkthrough) · [Evaluation](#evaluation) · [Architecture](docs/ARCHITECTURE.md)

## Why pending requests come first

| Metric | Starting value | Goal | Gap | Gap as a share of the goal |
|---|---:|---:|---:|---:|
| Monthly commission | ₹17,000 | ≥ ₹19,550 | ₹2,550 | 13.04% |
| Active customers | 350 | ≥ 400 | 50 | 12.50% |
| Unresolved requests | 45 | ≤ 15 | 30 | 200.00% |

The operator has 30 requests above a limit of 15. Dividing 30 by 15 gives a relative gap of 200%. This makes the backlog the first priority. The planner still proposes reviews for all three missed goals. For requests, it flags overdue items for review first.

## What an approved simulation saves

Open **Execution** to inspect the saved work for each approved task. In the recorded example, the operator received three outputs.

| Review | What the operator sees |
|---|---|
| Pending requests | Five request IDs in due-date order, starting with REQ0068. Request statuses stay unchanged. |
| Inactive customers | Five IDs ranked by days since the last completed service. The longest gap was 84 days. Each row requires policy review before any follow-up. |
| Service income | Five services ranked by commission decline. Money Transfer Assistance accounted for ₹1,400 of the ₹4,000 drop from P2 to P3. |

The ₹4,000 decline describes historical synthetic data. The [30-day comparison](#evaluation) separately models what might happen under assumed assistance.

## How it works

| Component | Responsibility |
|---|---|
| HTML, CSS and JavaScript | Display business metrics, policy evidence, decisions and execution history in Studio. |
| FastAPI and PostgreSQL | Serve business summaries and persist plan snapshots, approval decisions, results and audit events. |
| LangGraph and MCP | Coordinate diagnosis, planning and policy checks. The diagnosis step reads business summaries through MCP tools. |
| ChromaDB and source validation | Retrieve required policy passages by ID and check them against source records. Missing evidence blocks the plan. |
| Python rules and optional local Qwen | Python ranks goal gaps. In Ask Saathi, Qwen can suggest a question topic. The model cannot grant approval. |

The [architecture guide](docs/ARCHITECTURE.md) maps dashboard pages to API routes and shows the decision flow.

## Run locally

Use Python 3.12, Windows PowerShell and Docker Desktop with Docker Compose. Run commands from the repository root. The first policy index build may need internet access to download the embedding model.

### 1. Prepare a fresh environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

The Studio workflow requires FastAPI, Uvicorn, HTTPX and LangGraph. If the dependency file does not yet include them, install the missing packages in the active virtual environment.

```powershell
python -m pip install fastapi uvicorn httpx langgraph
```

Set the PostgreSQL database, user, password, host and port in the local `.env` file. The Compose configuration defaults to host port `5433`. Use a dedicated demo database.

If `CSP_API_KEY` is missing or blank, generate a key locally.

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Set `CSP_API_KEY` in `.env` to the generated 64 lowercase hexadecimal characters. Keep the key and `.env` out of Git, screenshots and recordings. This is a local application key. The default workflow requires no paid model API.

### 2. Initialize the demo data and policies

Use the supplied CSV files in `data/synthetic/`. If they are absent, run `python data/generate_data.py`, then `python data/generate_requests.py`, then `python data/generate_goals.py` before loading the database.

```powershell
docker compose up -d --wait
python database/init_db.py
python data/validate_policies.py
python -m database.load_data
python -m retrieval.vector_store
python -m retrieval.vector_store --verify
```

### 3. Launch Studio

For an existing setup, activate the environment, start PostgreSQL and launch Studio. Skip initialization when the data and policy index are already present.

```powershell
docker compose up -d --wait
python -m uvicorn frontend.studio:app --host 127.0.0.1 --port 8001 --reload
```

Open [Studio](http://127.0.0.1:8001/studio) and enter the local key. Keep the server terminal open. [API documentation](http://127.0.0.1:8001/docs) is available on the same port.

## Demo walkthrough

1. **Overview and Goal gaps** — Compare the three relative gaps. Open Requests to inspect the overdue count.
2. **AI Worker** — Select **Create plan** once. Note the saved run ID.
3. **Human review** — Inspect the proposed tasks and policy evidence. Select **Approve simulation**. Approval records permission for that version of the plan.
4. **Execution and Audit log** — Select **Run simulation**, inspect the saved tables, then select **Replay safely**. Look for `SIMULATED` on the first attempt and `REUSED` on replay. The second attempt reuses the saved result.
5. **Progress** — Select the same simulated run. Compare the two 30-day scenarios. Saved progress observations are tracked separately.
6. **Ask Saathi** — Ask “What is my monthly income?” Leave Local Qwen unchecked to use the rules-only path.

To demonstrate rejection, create a separate plan and reject it. The simulation button should be disabled and the audit log should show no execution attempts for that run.

## Evaluation

### 30-day synthetic comparison

Both scenarios use the same starting data and random seed (71). The assisted scenario applies assumed effects for verified review tasks.

| Metric | Control | Assisted | Difference | Assisted goal |
|---|---:|---:|---:|---|
| Monthly commission | ₹17,068 | ₹17,256 | +₹188 | ₹2,294 short |
| Active customers | 357 | 376 | +19 | 24 short |
| Unresolved requests | 27 | 10 | 17 fewer | Met |

The assisted scenario meets one goal. Monthly income becomes the next priority. **₹188 is a simulated difference between scenarios. Real business impact remains unmeasured.**

To reproduce the comparison, replace the prompt value with the full UUID from a successfully simulated run.

```powershell
$runId = Read-Host "Full simulated run ID"
python -m evaluation.impact --run-id $runId --seed 71
```

### Intent classification

In one local run, Python rules and Ollama with `qwen2.5:1.5b` each classified 11 of 15 synthetic questions correctly (73.33%). Median successful latency was approximately 0.018 ms for rules and 1,104 ms for Ollama. These timings depend on hardware. The sample covers question topics only.

Run the rules benchmark with `python -m evaluation.benchmark`. For the optional comparison, start Ollama with the model available locally. The following command writes the report displayed under **Walkthrough → AI benchmark**.

```powershell
python -m evaluation.benchmark --local --out evaluation/benchmark_results.json
```

## Verification

Run the test suite in a second terminal with the same virtual environment activated.

```powershell
python -m pytest tests -q --tb=line
python -m pip check
```

The recorded local run passed **276 tests and 6 subtests**. These include checks for approval, rejection, policy changes, replay, goal ranking and API responses.

For the optional browser check, keep Studio running, install Google Chrome and use a newly simulated run with all three reviews and nonempty tables. Older runs may lack saved outputs. Enter the unique first eight characters of its ID when prompted. Keep a saved benchmark report available for the final check.

```powershell
python -m pip install playwright
$runPrefix = Read-Host "Simulated run prefix"
python verify_dashboard.py $runPrefix
python verify_execution.py $runPrefix
```

The execution check compares the three saved tables with the run API and verifies income arithmetic. The dashboard checker compares selected dashboard values with API responses across 12 pages. It reads the local key from the environment and blocks workflow writes. All five check groups passed in the recorded demo. Agreement between the UI and API alone cannot establish that the underlying business assumptions are correct.

## Limitations

- This local demo uses a shared key. A multi-user deployment would need individual identities and permissions for reviewers.
- The operator initiates planning and simulation. Approval is required for the exact reviewed plan.
- The synthetic comparison models possible outcomes. Measuring actual lift would require independent observations from a real deployment.

Additional evidence is in the [evaluation report](docs/EVALUATION.md) and [synthetic reference trace](traces/reference_run.json). The trace includes mocked decisions.

## Author

Prachi Singh
