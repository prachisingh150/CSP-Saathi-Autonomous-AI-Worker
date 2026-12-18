# CSP साथी — Autonomous AI Business Growth Worker

An AI-driven business growth assistant designed to support
a Customer Service Point (CSP) entrepreneur in improving
business performance, customer engagement and service delivery.

## 1. Problem Statement

A simulated CSP entrepreneur is experiencing declining
commission income, reduced customer activity and unresolved
service requests.

The objective is to develop an autonomous AI worker capable
of identifying business problems, planning appropriate actions,
following operating policies and measuring progress towards
business goals.

## 2. Business Baseline

The project uses entirely synthetic business data.

| Metric | Baseline |
|---|---:|
| Total customers | 500 |
| Active customers | 350 |
| Inactive customers | 150 |
| Previous period income | ₹21,000 |
| Current period income | ₹17,000 |
| Income decline | 19.05% |
| Total service requests | 100 |
| Unresolved requests | 45 |
| Overdue requests | 30 |
| Reactivation candidates before consent checks | 130 |

## 3. Business Goals

| Metric | Current | Target |
|---|---:|---:|
| Commission income | ₹17,000 | ₹19,550 |
| Active customers | 350 | 400 |
| Unresolved requests | 45 | ≤ 15 |

The simulated goal period runs from 1 December 2026
to 30 December 2026.

These targets represent intended outcomes. Their achievement
has not yet been demonstrated.

## 4. Implementation Status

### Completed

- Synthetic customer data generation
- Service catalogue generation
- Historical service transactions
- Customer service requests
- Business goal definition
- Synthetic operating procedures
- Policy validation
- PostgreSQL database integration
- Database schema and integrity constraints
- Business performance analytics
- Automated testing

### Planned

- Context retrieval and source validation
- Retrieval-Augmented Generation (RAG)
- Tool permissions and execution controls
- Agent orchestration
- Human-in-the-loop approvals
- Persistent memory and checkpoints
- Failure recovery
- Inference strategy comparison
- Hindi user interface
- End-to-end evaluation

## 5. Technology Stack

| Component | Technology | Status |
|---|---|---|
| Programming language | Python 3.12 | Implemented |
| Database | PostgreSQL 16 | Implemented |
| Containerization | Docker Compose | Implemented |
| Data processing | Pandas | Implemented |
| Synthetic data | Faker | Implemented |
| Database driver | Psycopg | Implemented |
| Testing | Pytest | Implemented |
| Vector retrieval | ChromaDB | Planned |
| Agent orchestration | LangGraph | Planned |
| Backend API | FastAPI | Planned |
| User interface | Streamlit | Planned |

## 6. Project Structure

```text
CSP-Saathi-Autonomous-AI-Worker/
├── data/
│   ├── synthetic/
│   ├── policies/
│   │   └── operating_procedures.json
│   ├── generate_data.py
│   ├── generate_requests.py
│   ├── generate_goals.py
│   └── validate_policies.py
├── database/
│   ├── connection.py
│   ├── schema.sql
│   ├── init_db.py
│   ├── load_data.py
│   └── analytics.py
├── docs/
│   ├── BUSINESS_CONTEXT.md
│   ├── GOALS.md
│   ├── ARCHITECTURE_DECISIONS.md
│   └── LEARNING_NOTE.md
├── tests/
│   ├── test_analytics.py
│   └── test_policies.py
├── .env.example
├── .gitignore
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## 7. Installation and Setup

### Prerequisites

- Python 3.12
- Docker Desktop
- Git

The following commands use Windows PowerShell.

### Clone the repository

```powershell
git clone https://github.com/prachisingh150/CSP-Saathi-Autonomous-AI-Worker.git
cd CSP-Saathi-Autonomous-AI-Worker
```

### Create a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### Configure environment variables

```powershell
Copy-Item .env.example .env
```

Set a secure local PostgreSQL password in `.env`.

Use the configured host port for PostgreSQL.

Never commit actual credentials.

### Start PostgreSQL

```powershell
docker compose up -d --wait
```

### Verify database connectivity

```powershell
python database/connection.py
```

### Initialize database tables

```powershell
python database/init_db.py
```

## 8. Synthetic Data

The repository includes pre-generated synthetic datasets.

To regenerate the datasets for a fresh database, execute
the following commands in order.

```powershell
python data/generate_data.py
python data/generate_requests.py
python data/generate_goals.py
```

### Dataset Summary

| Dataset | Records |
|---|---:|
| Customers | 500 |
| Services | 5 |
| Service history | 7,020 |
| Service requests | 100 |
| Business goals | 3 |
| Operating policies | 7 |
| Total | 7,635 |

## 9. Validate Operating Policies

```powershell
python data/validate_policies.py
```

Policy validation checks include:

- Required policy fields
- Approval status
- Effective dates
- Expiration dates
- Duplicate policies
- Invalid policy versions
- Missing mandatory policies
- Empty rules

## 10. Load Data into PostgreSQL

```powershell
python -m database.load_data
```

The loader is designed to support repeated execution
without creating duplicate records.

Run the command again to verify idempotency.

## 11. Run Business Analytics

```powershell
python -m database.analytics
```

The analytics module evaluates:

- Commission income trends
- Customer activity
- Income decline
- Service performance
- Unresolved requests
- Overdue requests
- Reactivation candidates
- Business goal gaps

Business metrics are calculated using deterministic SQL
queries.

## 12. Automated Testing

Ensure PostgreSQL is running and the synthetic data
has been loaded.

```powershell
python -m pytest tests -v
```

### Day 1 Test Results

| Test Category | Passed |
|---|---:|
| Business analytics | 30 |
| Policy validation | 12 |
| Total | 42 |

These tests cover the current data and analytics layer.

Agent behaviour, failure recovery and autonomous execution
will be evaluated separately.

## 13. Safety and Privacy

- All customer data is synthetic.
- Operating procedures are fictional.
- No real financial transactions are performed.
- No real customers are contacted.
- Credentials are excluded from version control.
- Human approval and execution safeguards are planned
  for the agent workflow.

## 14. Documentation

- [Business Context](docs/BUSINESS_CONTEXT.md)
- [Business Goals](docs/GOALS.md)
- [Architecture Decisions](docs/ARCHITECTURE_DECISIONS.md)
- [Learning Note](docs/LEARNING_NOTE.md)

## 15. Development Approach

AI assistance has been used for implementation guidance,
code generation, debugging and explanations.

The project is being developed incrementally through
local implementation, execution, testing and verification.

## 16. Current Limitations

- Business data is simulated.
- Business improvements have not yet been demonstrated.
- Autonomous agent execution is under development.
- Policy validation currently focuses on structured checks.
- End-to-end evaluation is pending.

## Author

Prachi Singh