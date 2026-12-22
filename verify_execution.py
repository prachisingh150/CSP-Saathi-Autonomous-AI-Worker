"""Step 88.2. Compare a saved Studio run with its rendered tables, using local GETs only."""
import os
import sys
from datetime import date
from decimal import Decimal
from uuid import UUID

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, expect, Error

BASE = "http://127.0.0.1:8001"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def money(text):
    return Decimal(str(text).replace("₹", "").replace(",", "").replace("−", "-").strip())



def verify(page, key, prefix):
    page.set_default_timeout(30000)
    loc = page.locator

    def capture(path, action):
        with page.expect_response(BASE + path, timeout=60000) as pending:
            action()
        response = pending.value
        check(response.ok, f"{path} returned HTTP {response.status}")
        return response.json()

    def table(selector, expected):
        check(isinstance(expected, list) and expected, f"{selector}: choose a run with saved rows")
        expect(loc(selector)).to_be_visible()
        rows = loc(selector + " tr")
        expect(rows).to_have_count(len(expected))
        return [tr.locator("td").all_text_contents() for tr in rows.all()]

    def day(value):
        d = date.fromisoformat(value)
        months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
        return f"{d.day} {months[d.month - 1]} {d.year}"

    page.goto(BASE + "/studio")
    loc("#key").fill(key)
    capture("/dashboard", loc("#open").click)
    runs = capture("/runs", loc('#menu a[href="#worker"]').click)
    ids = [r["run_id"] for r in runs if r["run_id"].startswith(prefix)]
    check(len(ids) == 1, "Use a unique saved run ID prefix from the dashboard.")
    rid = str(UUID(ids[0]))
    run = capture("/runs/" + rid, lambda: loc("#runs").select_option(rid))
    check(run["run_id"] == rid and run["status"] == "SIMULATED" and run["decision"] == "APPROVE",
          "Select an approved, simulated run.")
    loc('#menu a[href="#execution"]').click()
    expect(loc("#badge")).to_have_text("SIMULATED")

    requests = run.get("worklist")
    rows = table("#worklistRows", requests)
    for i, (cells, item) in enumerate(zip(rows, requests), 1):
        check(cells[:2] == [str(item["priority"]), item["request_id"]] and
              cells[2].replace(" Sept ", " Sep ") == day(item["due_date"]), f"Request row {i}")
    print("PASS  Pending requests:", len(rows))

    customers = run.get("customer_worklist")
    rows = table("#customerListRows", customers)
    for i, (cells, item) in enumerate(zip(rows, customers), 1):
        check(item["review_status"] == "REQUIRES_POLICY_REVIEW" and
              cells[:2] == [str(item["priority"]), item["customer_id"]] and
              cells[2].replace(" Sept ", " Sep ") == day(item["last_service_date"]) and
              cells[3:] == [str(item["inactive_days"]), "Policy review required"], f"Customer row {i}")
    print("PASS  Inactive customers:", len(rows))

    report = run.get("service_income_review")
    check(report, "Select a newer run with an income report.")
    rows = table("#incomeReviewRows", report["items"])
    for i, (cells, item) in enumerate(zip(rows, report["items"]), 1):
        expected = [str(item["priority"]), item["service_name"],
                    f"{item['P2_completed']} → {item['P3_completed']}"]
        amounts = [money(item[k]) for k in ("P2", "P3", "decline")]
        check(cells[:3] == expected and list(map(money, cells[3:])) == amounts and
              amounts[0] - amounts[1] == amounts[2], f"Service row {i}")
    print("PASS  Service income rows:", len(rows))
    expect(loc("#incomeSummary")).to_be_visible()
    totals = [money(report[k]) for k in ("P2", "P3", "net_change")]
    check(list(map(money, loc("#incomeSummary strong").all_text_contents())) == totals and
          totals[1] - totals[0] == totals[2], "Income totals or net change mismatch")
    print("PASS  Net change INR", totals[2])


def main():
    load_dotenv(".env")
    key = os.getenv("CSP_API_KEY")
    check(key, "Missing CSP_API_KEY in .env")
    check(len(sys.argv) == 2, "Usage: python verify_execution.py RUN_PREFIX")
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(service_workers="block")
            def guard(route):
                req = route.request
                if req.method == "GET" and req.url.startswith(BASE + "/"):
                    route.continue_()
                else:
                    route.abort()
            page.route("**/*", guard)
            verify(page, key, sys.argv[1])
        finally:
            browser.close()


if __name__ == "__main__":
    try:
        main()
    except (Error, AssertionError, ValueError, ArithmeticError, KeyError, IndexError) as exc:
        print("CHECK FAILED:", str(exc).splitlines()[0])
        sys.exit(1)
