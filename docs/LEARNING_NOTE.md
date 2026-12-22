# CSP Saathi | What I learned about safe retries

## The problem

An operator can lose the connection just after clicking **Run simulation**. If the result was already saved, a second click could duplicate the work. I explored idempotency, which means that repeating the same approved action should preserve its original result. Each attempt should still appear in the audit log.

## What I tried and what failed

I tested the executor's rollback path. During one full test run, `test_audit_rollback` failed at the assertion comparing the expected and recorded audit entries. The other 251 tests passed. The shortened output hid the differing field, so I cannot identify the precise cause from that log.

I checked the audit tests separately after revising the executor. All three passed, including rollback, reuse and retry. The full suite at that stage returned to 252 passing tests and six passing subtests.

## What changed in the workflow

The worker now saves review outputs for the approved run. On replay it can retrieve the original request list, customer list and income analysis even if the source data has changed. The operator can see which work was saved and which was reused. A changed plan or mismatched decision prevents the old snapshot from being displayed as current.

I also learned to distinguish a known failure from an uncertain outcome. A temporary lock failure can trigger limited retries. If the outcome is unknown, the API stops for review. Before retrying, I would check the saved result and the audit log.

## How I verified the behavior

- In Studio, the first attempt showed three SIMULATED entries. The second showed three REUSED entries.
- I compared the saved outputs with API responses and ran the browser checks. The execution check verified five pending requests, five inactive customers and five service rows. The income totals fell from ₹21,000 to ₹17,000.
- The final recorded local suite passed 276 tests and six subtests. These checks used synthetic data. They do not establish how an external banking system would handle retries.

The [reference trace](../traces/reference_run.json) uses mocked decisions and separate rollback branches. Its injected lock failure ends in REVIEW_REQUIRED. The later successful branch starts from a reset test fixture.

## My contribution and AI assistance

I assembled the prototype locally, ran the database, API and browser checks, and used the results to test approval, replay and failure handling. I used ChatGPT for design suggestions, code and test generation, debugging, simulation assumptions and documentation.

## What I would test next

I would interrupt the connection after a database commit but before the browser receives the response. After reconnecting, I would check that the operator can recover the saved result and that a second attempt creates no duplicate work.
