"""Save synthetic KPI observations. No approval, execution or customer data."""
import argparse  # Terminal se observation number aur scenario padho.
import asyncio  # Async MCP diagnosis ko run karo.
import json  # Terminal mein report readable banao.
from decimal import Decimal  # Paise ki calculation mein float rounding se bacho.
from psycopg.types.json import Jsonb  # Python dictionary ko PostgreSQL JSONB mein bhejo.
from database.connection import get_connection  # Project ki existing database settings use karo.
from agents.evaluator import evaluate  # Wahi verified business goals aur units check karo.
from agents.diagnosis import diagnose  # Sirf current business summaries padho.
from agents.state import create_initial_state  # Har reading ke liye fresh state banao.


def snapshot(state):  # Sirf zaroori aggregate values rakho.
    metrics = evaluate(state)["evaluation_results"]["metrics"]  # Evaluator se validated numbers lo.
    return {  # Har metric ke liye ek chhoti dictionary banao.
        name: {key: item[key] for key in ("current", "target", "unit")}  # Customer fields exclude karo.
        for name, item in metrics.items()  # Teeno metrics par loop chalao.
    }


def compare(previous, current):  # Do observations ka direction samjho.
    trends = {}  # Har metric ka result yahan aayega.
    for name, item in current.items():  # Ek baar mein ek goal dekho.
        old = previous[name]  # Pichhli reading mein same metric dhundo.
        if old["unit"] != item["unit"] or Decimal(old["target"]) != Decimal(item["target"]):
            trends[name] = "GOAL_CHANGED"  # Badla hua goal compare karne se bacho.
            continue  # Agla metric check karo.
        delta = Decimal(item["current"]) - Decimal(old["current"])  # Aaj ki value minus pichhli value.
        if name == "unresolved_requests":  # Pending requests kam hona better hai.
            delta = -delta  # Is metric ke liye improvement ki direction ulat do.
        trends[name] = "IMPROVED" if delta > 0 else "WORSENED" if delta < 0 else "UNCHANGED"
    return trends  # Teenon trends caller ko do.


def remember(db, scenario, observation, state):  # Caller database transaction control karta hai.
    if scenario not in ("control", "experiment") or type(observation) is not int or observation < 1:
        raise ValueError("Use control or experiment and a positive observation number.")
    current = snapshot(state)  # Validation fail hui toh kuch save nahi hoga.
    db.execute("""
        CREATE TABLE IF NOT EXISTS csp_progress (
            scenario TEXT NOT NULL,
            observation INTEGER NOT NULL CHECK (observation > 0),
            metrics JSONB NOT NULL,
            recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (scenario, observation)
        )
    """)  # Ek scenario mein har number ki ek hi entry allowed hai.
    saved = db.execute("""
        INSERT INTO csp_progress (scenario, observation, metrics)
        VALUES (%s, %s, %s) ON CONFLICT DO NOTHING RETURNING observation
    """, (scenario, observation, Jsonb(current))).fetchone()  # Duplicate par None milta hai.
    if saved is None:  # Number pehle se exist karta hai.
        existing = db.execute(
            "SELECT metrics FROM csp_progress WHERE scenario = %s AND observation = %s",
            (scenario, observation),  # Sirf isi scenario ka same number dekho.
        ).fetchone()[0]  # Pehle column ka JSONB dictionary milta hai.
        if existing != current:  # Purani history ko silently overwrite mat karo.
            raise ValueError("Observation already has different data. Use a new number.")
    prior = db.execute("""
        SELECT observation, metrics FROM csp_progress
        WHERE scenario = %s AND observation < %s
        ORDER BY observation DESC LIMIT 1
    """, (scenario, observation)).fetchone()  # Isi scenario ki nearest earlier reading lo.
    trends = compare(prior[1], current) if prior else {}  # First reading par comparison possible nahi hai.
    review = [k for k, v in trends.items() if v in ("WORSENED", "GOAL_CHANGED")]  # Manual attention list.
    return {
        "scenario": scenario, "observation": observation,  # Is reading ki identity.
        "write": "SAVED" if saved else "REUSED",  # Repeat aur fresh reading distinguish karo.
        "previous": prior[0] if prior else None,  # Kiske against compare kiya.
        "metrics": current, "trends": trends,  # Numbers aur direction dono dikhao.
        "review_next": review,  # Suggestion only, kisi action ko approve nahi karta.
        "business_impact": "NOT_MEASURED",  # Change ka cause abhi establish nahi hua.
    }


if __name__ == "__main__":  # Import karne par database write nahi hoga.
    parser = argparse.ArgumentParser()  # Command line arguments ka parser banao.
    parser.add_argument("observation", type=int)  # Reading ka number compulsory hai.
    parser.add_argument("--scenario", choices=["control", "experiment"], default="control")
    args = parser.parse_args()  # User ke inputs padho.
    state = create_initial_state("Observe synthetic business progress.")  # Fresh state banao.
    state.update(asyncio.run(diagnose(state)))  # MCP se current data lao, koi simulation nahi.
    try:
        with get_connection() as db:  # Success par commit aur exception par rollback hoga.
            report = remember(db, args.scenario, args.observation, state)  # Save aur compare karo.
    except ValueError as error:  # Invalid ya conflicting reading ko cleanly report karo.
        raise SystemExit(str(error)) from None  # Long traceback ke bina stop karo.
    print(json.dumps(report, indent=2))  # Commit hone ke baad report print karo.
