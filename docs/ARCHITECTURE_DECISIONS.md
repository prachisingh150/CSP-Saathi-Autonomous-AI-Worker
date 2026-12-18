# Architecture Decisions

## Project

CSP Saathi — Autonomous AI Business Growth Worker

## ADR-001: Synthetic Business Environment

### Decision

Use reproducible synthetic business datasets.

### Reason

The assignment requires a controlled environment without
real customer information or banking transactions.

### Implementation

- Python-based synthetic data generation
- Fixed random seed
- 500 synthetic customers
- Five service categories
- 7,020 historical service records
- 100 customer service requests

### Limitation

Synthetic business behaviour cannot fully represent
real-world customer behaviour.

---

## ADR-002: PostgreSQL for Structured Data

### Decision

Use PostgreSQL as the primary relational database.

### Reason

The application requires relational integrity,
transaction management, persistent storage and
structured business analytics.

### Implementation

- Primary and foreign keys
- Check constraints
- Transactional data ingestion
- Database indexes
- JSONB policy storage

---

## ADR-003: Docker-Based Database Deployment

### Decision

Run PostgreSQL 16 using Docker Compose.

### Reason

Containerization simplifies environment reproduction
and reduces dependency on local database installations.

### Implementation

- PostgreSQL 16 container
- Persistent named volume
- Database health checks
- Environment-based configuration
- Localhost-only port binding

---

## ADR-004: Deterministic Business Calculations

### Decision

Use SQL and Python for business metric calculations.

### Reason

Financial calculations, customer counts and deadline
checks require predictable and verifiable results.

### Implementation

- Monthly commission aggregation
- Income decline calculation
- Customer inactivity detection
- Overdue request identification
- Business goal gap calculation

LLM-based reasoning will be introduced for interpretation,
planning and language generation.

---

## ADR-005: Idempotent Data Ingestion

### Decision

Use temporary staging tables and conflict detection
during database ingestion.

### Reason

Repeated ingestion of the same dataset should preserve
the existing database state.

### Implementation

- Primary key enforcement
- ON CONFLICT DO NOTHING
- Incoming record comparison using EXCEPT
- Transaction rollback on conflicting records
- Record count verification

---

## ADR-006: Policy Validation

### Decision

Validate operating procedures before database ingestion.

### Reason

An autonomous worker must identify missing, invalid,
expired or unapproved operating procedures.

### Implementation

- Mandatory metadata validation
- Policy version checks
- Effective and expiry date validation
- Duplicate policy detection
- Required policy verification
- Operating rule validation

### Current Limitation

Independent policy source authentication, semantic
contradiction detection and runtime tool authorization
remain future implementation tasks.

---

## ADR-007: Read-Only Business Analytics

### Decision

Execute analytical SQL queries using read-only
database transactions.

### Reason

Business analysis should not accidentally modify
operational records.

### Implementation

- Read-only PostgreSQL transactions
- Parameterized SQL queries
- Reusable analytics functions

---

## ADR-008: Automated Testing

### Decision

Use Pytest for automated validation.

### Reason

The project requires reproducible verification of
business calculations, data consistency and failure
handling.

### Verified Results

- 30 business analytics tests passed
- 12 policy validation tests passed
- 42 total automated tests passed

### Future Evaluation

- Agent execution reliability
- Human approval handling
- Tool failure recovery
- Workflow interruption recovery
- Duplicate action prevention
- Inference cost and latency