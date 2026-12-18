# Learning Note

## Day 1 — Business Data and Reliability

### Concepts Explored

- Reproducible synthetic data generation
- Relational database design
- Referential integrity
- Transactional data ingestion
- Idempotency
- Policy validation
- Deterministic business analytics

## Development Observations

### 1. Missing Operating Procedure File

The policy validator initially failed because the expected
JSON document was unavailable.

After creating the file, validation failed again because
the document was empty.

The operating procedures were subsequently added and
policy validation was tested using valid and invalid inputs.

### Learning

A document's existence alone does not establish that
it contains valid or usable evidence.

The system must verify document structure, required
metadata and operational validity.

---

### 2. PostgreSQL Port Binding Failure

The initial Docker Compose configuration attempted to
publish PostgreSQL through host port 5433.

Windows rejected the port binding.

The host port configuration was changed, and PostgreSQL
was subsequently initialized successfully.

### Learning

Container ports and host ports serve different purposes.
Environment-based configuration makes deployment settings
easier to change.

---

### 3. Customer Inactivity and Reactivation

The synthetic business environment contains 500 registered
customers and 350 currently active customers.

Although 150 customers are inactive, only 130 have
previously completed a service.

The remaining 20 customers have no successful historical
activity.

### Learning

Customer inactivity and customer reactivation eligibility
require different business definitions.

Previous activity and consent must be considered before
proposing customer-specific follow-up actions.

---

### 4. Automated Testing

A total of 42 automated tests were executed successfully.

The tests cover business performance, customer activity,
consent classification, service requests, business goals
and operating procedure validation.

### Learning

Negative test cases are important for verifying that
invalid inputs and unreliable operating procedures
are rejected.

---

## Further Exploration

- Fail-closed authorization
- Persistent agent checkpoints
- Human-in-the-loop execution
- Idempotent tool execution
- Semantic policy retrieval
- Model routing and evaluation