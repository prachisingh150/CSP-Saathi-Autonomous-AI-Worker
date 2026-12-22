"""Run from the CSP Saathi project root with Studio open on port 8001."""
import os
import sys
from decimal import Decimal
from uuid import UUID

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, expect, Error

BASE = "http://127.0.0.1:8001"
KEYS = ["monthly_income", "active_customers", "unresolved_requests"]
LABELS = ["Monthly income", "Active customers", "Pending requests"]
TASKS = {"REVIEW_BACKLOG": "Review pending requests",
         "REVIEW_REACTIVATION": "Review inactive customers",
         "REVIEW_SERVICE_INCOME": "Review service income"}


def same(actual, expected, name):
    if actual != expected:
        raise ValueError(f"{name} mismatch. UI {actual!r}, expected {expected!r}")


def number(text):
    return Decimal(str(text).replace("₹", "").replace(",", "").replace("−", "-").strip())


def verify(page, key, prefix):
    page.set_default_timeout(20000)
    loc = page.locator

    def go(tab):
        loc(f'#menu a[href="#{tab}"]').click()
        expect(loc("#" + tab)).to_be_visible()

    def capture(path, action):
        with page.expect_response(BASE + path, timeout=60000) as result:
            action()
        response = result.value
        if not response.ok:
            raise RuntimeError(f"{path} returned HTTP {response.status}")
        return response.json()

    def values(selector):
        return [number(v) for v in loc(selector).all_text_contents()]

    def rows(selector):
        return [row.locator("td").all_text_contents() for row in loc(selector).all()]

    page.goto(BASE + "/studio")
    loc("#key").fill(key)
    with page.expect_response(BASE + "/progress?scenario=experiment") as progress:
        dashboard = capture("/dashboard", loc("#open").click)
    if not progress.value.ok:
        raise RuntimeError(f"Progress HTTP {progress.value.status}")
    history = progress.value.json()["observations"]
    go("overview")
    metrics = [dashboard["metrics"][k] for k in KEYS]
    current = [number(m["current"]) for m in metrics]
    same(values("#cards .value"), current, "Overview")
    same(loc("#focus").text_content(), dict(zip(KEYS, LABELS)).get(dashboard["focus"], "All goals met"), "Focus")
    go("analytics")
    for i, m in enumerate(metrics):
        target = number(m["target"])
        gap = max(Decimal(0), (current[i]-target) if i == 2 else (target-current[i]))
        same(number(m["gap"]), gap, KEYS[i] + " API gap")
        line = loc("#breakdown .line").nth(i)
        parts = line.locator(".sub").text_content().split()
        same([number(parts[0]), number(parts[3])], [gap, target], KEYS[i] + " goal")
        pct = line.locator(".number").text_content()
        if target > 0:
            if abs(number(pct.rstrip("%")) - gap*100/target) > Decimal("0.00501"):
                raise ValueError(KEYS[i] + " relative gap mismatch")
        else:
            same(pct, "N/A", "Zero target")
    print("PASS  Overview and goal gaps")
    income = capture("/income-growth", lambda: go("income"))
    expect(loc("#income .chart strong")).to_have_count(len(income["history"]))
    amounts = [number(p["income"]) for p in income["history"]]
    same(values("#income .chart strong"), amounts, "Income history")
    same(amounts[-1], current[0], "P3 vs overview")
    same(number(income["target"]), number(metrics[0]["target"]), "Income target")
    for i, tab, fields in [
        (1, "customers", ["total_customers", "active_customers", "inactive_customers"]),
        (2, "requests", ["total_requests", "resolved_requests", "unresolved_requests", "overdue_requests"])]:
        data = capture("/"+tab, lambda: go(tab))
        expect(loc(f"#{tab} .chart strong")).to_have_count(len(fields))
        same(values(f"#{tab} .chart strong"), [number(data[k]) for k in fields], tab)
        same(number(data[KEYS[i]]), current[i], tab + " vs overview")
    print("PASS  Income, customers and requests")
    runs = capture("/runs", lambda: go("worker"))
    ids = [r["run_id"] for r in runs if r["run_id"].startswith(prefix)]
    if len(ids) != 1:
        raise ValueError("Choose a unique SIMULATED run prefix from Saved run and pass it after the filename.")
    rid = str(UUID(ids[0]))
    path = "/runs/" + rid
    run = capture(path, lambda: loc("#runs").select_option(rid))
    same(run["run_id"], rid, "Saved run")
    same(run["status"], "SIMULATED", "Run status")
    expect(loc("#badge")).to_have_text("SIMULATED")
    for tab, box, field in [("worker","tasks","actions"), ("review","plan","actions"),
                            ("execution","results","results")]:
        go(tab)
        items = run[field]
        if not items:
            raise ValueError("Missing " + field)
        same(loc(f"#{box} .line b").all_text_contents(),
             [TASKS.get(a["task"], a["task"]) for a in items], tab)
        for i, item in enumerate(items):
            line = loc(f"#{box} .line span").nth(i).text_content()
            same(number(line.split()[1]), number(item["gap"]), tab + " gap")
            same(line.split(" · ")[-1], item["status"], tab + " status")
    go("audit")
    expect(loc("#receipt")).to_contain_text(rid)
    same(run["decision"], "APPROVE", "Decision")
    expect(loc("#receipt")).to_contain_text("APPROVE")
    if not run["audit"]:
        raise ValueError("Missing audit")
    same(rows("#events tr"), [[str(a["attempt"]), TASKS.get(a["task"], a["task"]),
         a["outcome"], a["retry"], a["reason"] or "—"] for a in run["audit"]], "Audit")
    print("PASS  Worker, review, execution and audit")
    impact = capture(path + "/impact", lambda: go("memory"))
    same(impact["run_id"], rid, "Impact run")
    expect(loc("#impactBody tbody tr")).to_have_count(3)
    for i, row in enumerate(rows("#impactBody tbody tr")):
        k = KEYS[i]
        same(row[0], LABELS[i], k)
        same([number(row[1]), number(row[2])],
             [number(impact[arm][k]["current"]) for arm in ("control","assisted")], k)
    diff = number(impact["assisted"][KEYS[0]]["current"]) - number(impact["control"][KEYS[0]]["current"])
    same(number(impact["difference_inr"]), diff, "API income difference")
    same(number(loc("#impactBody h2").text_content().split()[0]), diff, "UI income difference")
    saved = rows("#rows tr")
    same(len(saved), len(history), "Progress count")
    for row, obs in zip(saved, history):
        same(row[0], "#" + str(obs["observation"]), "Observation")
        same(list(map(number, row[1:])), [number(obs["metrics"][k]["current"]) for k in KEYS], "Progress")
    print(f"PASS  Impact INR {diff}, progress rows {len(saved)}")
    go("assistant")
    loc("#local").uncheck()
    loc("#question").fill("What is my monthly income?")
    answer = capture("/assistant", loc("#ask").click)
    expect(loc("#answer")).to_have_text(answer["text"])
    same(answer["topic"], "monthly_income", "Assistant topic")
    go("guide")
    report = capture("/benchmark", loc("#benchmarkPanel summary").click)
    expect(loc("#benchmarkBody tbody tr")).to_have_count(len(report["methods"]))
    for row, m in zip(rows("#benchmarkBody tbody tr"), report["methods"]):
        same(row[:2], [m["label"], f'{m["correct"]}/{m["attempted"]}'], "Benchmark")
        same(number(row[2].rstrip("%")), number(m["accuracy"]), "Accuracy")
    print("PASS  Ask Saathi and benchmark")


def main():
    load_dotenv(".env")
    key = os.getenv("CSP_API_KEY")
    if not key:
        raise RuntimeError("CSP_API_KEY missing. Run from the project root.")
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(service_workers="block")
            # Restrict this check to local reads and one assistant question.
            def guard(route):
                r = route.request
                if (r.method == "GET" and r.url.startswith(BASE + "/")) or (
                        r.method == "POST" and r.url == BASE + "/assistant"):
                    route.continue_()
                else:
                    route.abort()
            page.route("**/*", guard)
            verify(page, key, sys.argv[1] if len(sys.argv) > 1 else "c68ac5b8")
        finally:
            browser.close()


if __name__ == "__main__":
    try:
        main()
    except (Error, AssertionError, RuntimeError, ValueError) as exc:
        print("CHECK FAILED:", str(exc).splitlines()[0])
        sys.exit(1)
