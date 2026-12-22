"""Step 75. Read-only questions about synthetic business metrics."""
import argparse
import asyncio
import json
import re
from http.client import HTTPConnection, HTTPException

from inference.brief import MODEL, brief

# Har topic ka evaluator key, English aur Hindi label, aur review suggestion.
TOPICS = {
    "income": ("monthly_income", "Monthly income (INR)", "मासिक आय (रुपये)",
               "Review commission by service.", "हर सेवा का कमीशन जाँचें।"),
    "customers": ("active_customers", "Active customers", "सक्रिय ग्राहक",
                  "Review inactive customer counts.", "निष्क्रिय ग्राहकों की संख्या जाँचें।"),
    "requests": ("unresolved_requests", "Pending requests", "लंबित अनुरोध",
                 "Review the oldest requests first.", "सबसे पुराने अनुरोध पहले देखें।"),
}
INTENTS = ["priority", *TOPICS, "unknown"]


def rule_intent(question):
    # Pehle priority ka sawaal check karo, phir individual metrics.
    q = question.casefold()
    if re.search(r"\b(priority|first|pehle|pahle|focus)\b|पहले|प्राथमिकता", q):
        return "priority"
    patterns = {
        "income": r"\b(income|commission|kamai|revenue)\b|कमाई|आय|कमीशन",
        "customers": r"\b(customers?|clients?|grahak)\b|ग्राहक",
        "requests": r"\b(requests?|pending|backlog|tickets?)\b|अनुरोध|लंबित|पेंडिंग",
    }
    matches = [key for key, pattern in patterns.items() if re.search(pattern, q)]
    if len(matches) > 1:
        return "ambiguous"
    return matches[0] if matches else "unknown"


def classify(question):
    # Ollama ko sirf sawaal milega. Report, customer list aur actions nahi.
    payload = {
        "model": MODEL, "stream": False,
        "options": {"temperature": 0, "num_predict": 64},
        "prompt": (
            "Classify a Hindi, Hinglish or English business question. "
            "Use priority for what to review first, income for earnings, "
            "customers for active customer counts, requests for backlog, "
            "unknown for anything else. Never choose a business priority. "
            "Return only JSON with one intent. Question: " + json.dumps(question, ensure_ascii=False)
        ),
        "format": {"type": "object", "required": ["intent"], "additionalProperties": False,
                   "properties": {"intent": {"type": "string", "enum": INTENTS}}},
    }
    conn = HTTPConnection("127.0.0.1", 11434, timeout=20)
    try:
        conn.request("POST", "/api/generate", json.dumps(payload), {"Content-Type": "application/json"})
        response = conn.getresponse()
        raw = response.read(65537)
        if response.status != 200 or len(raw) > 65536:
            raise ValueError("Invalid HTTP response")
        data = json.loads(raw)
        if (not isinstance(data, dict) or data.get("done") is not True
                or data.get("done_reason") == "length" or not isinstance(data.get("response"), str)):
            raise ValueError("Incomplete reply")
        answer = json.loads(data["response"])
        if not isinstance(answer, dict) or set(answer) != {"intent"} or answer["intent"] not in INTENTS:
            raise ValueError("Unexpected intent")
        return answer["intent"]
    finally:
        conn.close()


def ask(report, question, *, lang="en", local=False):
    if lang not in ("hi", "en") or not 1 <= len(question.strip()) <= 240:
        raise ValueError("Use hi or en and a question of 1 to 240 characters.")
    ranking = brief(report)  # Python hi relative gap calculate karega.
    if ranking["mode"] == "SKIPPED":
        return ranking
    focus = ranking["focus"]
    intent = rule_intent(question)
    result = {"focus": focus, "mode": "RULES"}
    if local and intent != "ambiguous":
        try:
            guess = classify(question.strip())
            if intent == "unknown" and guess != "unknown":
                intent = guess
                result["mode"] = "MODEL_SUGGESTED"
            elif guess == intent and intent != "unknown":
                result["mode"] = "INTENT_MATCH"
            else:
                result.update(mode="RULES_FALLBACK", reason="Intent disagreement or unknown")
        except (OSError, HTTPException, ValueError, RecursionError) as error:
            result.update(mode="RULES_FALLBACK", reason=type(error).__name__)
    hi = lang == "hi"
    if intent in ("ambiguous", "unknown"):
        return {**result, "topic": None, "text": (
            "एक विषय चुनें — प्राथमिकता, आय, ग्राहक या लंबित अनुरोध।" if hi else
            "Choose one topic — priority, income, active customers or pending requests.")}
    # Topic user ka sawaal hai. Focus poore business ki priority hai.
    topic = focus if intent == "priority" else TOPICS[intent][0]
    if topic is None:
        return {**result, "topic": None, "text": "सभी लक्ष्य पूरे हैं।" if hi else "All goals are met."}
    _, en_name, hi_name, en_tip, hi_tip = next(t for t in TOPICS.values() if t[0] == topic)
    item = report["evaluation_results"]["metrics"][topic]
    current, target, gap = (item[k] for k in ("current", "target", "gap"))
    limit = topic == "unresolved_requests"
    if hi:
        label = "अधिकतम सीमा" if limit else "लक्ष्य"
        text = f"{hi_name} — अभी {current}, {label} {target}। "
        text += "लक्ष्य पूरा है।" if item["met"] else (
            f"सीमा से {gap} अधिक। " if limit else f"लक्ष्य से {gap} कम। ") + hi_tip
    else:
        label = "limit" if limit else "target"
        text = f"{en_name} — current {current}, {label} {target}. "
        text += "Goal met." if item["met"] else (
            f"{gap} above limit. " if limit else f"{gap} below target. ") + en_tip
    return {**result, "topic": topic, "text": text}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--question", required=True, help="Generic question only. Omit personal information.")
    parser.add_argument("--lang", choices=("en", "hi"), default="en")
    parser.add_argument("--local", action="store_true", help="Send the question to local Ollama")
    args = parser.parse_args()
    if not 1 <= len(args.question.strip()) <= 240:
        parser.error("Enter a question of 1 to 240 characters.")
    from agents.diagnosis import diagnose
    from agents.evaluator import evaluate
    from agents.state import create_initial_state

    state = create_initial_state("Preview current synthetic business metrics.")
    state.update(asyncio.run(diagnose(state)))
    report = {"status": "COMPLETED", **evaluate(state)}
    print(json.dumps(ask(report, args.question, lang=args.lang, local=args.local),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
