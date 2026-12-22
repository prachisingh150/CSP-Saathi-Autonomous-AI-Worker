"""Read-only CSP Saathi briefing. Use only synthetic evaluator results."""
import sys  # Debug messages stderr par rakho, taaki JSON output clean rahe.
import argparse  # Terminal se mode aur optional run ID padhenge.
import asyncio  # Preview mein asynchronous MCP diagnosis chalata hai.
import json  # Model request aur response ko JSON mein convert karta hai.
from decimal import Decimal  # Income aur counts ko exact decimal values mein padhta hai.
from http.client import HTTPConnection, HTTPException  # Direct local HTTP connection banata hai.
from time import perf_counter  # Elapsed time measure karta hai.
from uuid import UUID  # Resume ID validate karta hai.

MODEL = "qwen2.5:1.5b"  # Local model ka exact tag.
TIPS = {  # Sirf in teen internal review suggestions ko display kar sakte hain.
    "monthly_income": "Monthly income target se INR {gap} kam hai. Service-wise commission check karein.",
    "active_customers": "Active customer target se {gap} kam hain. Inactive customer counts review karein.",
    "unresolved_requests": "Pending requests limit se {gap} zyada hain. Sabse purani requests pehle review karein.",
}


def ask_local(gaps):  # Model ko sirf aggregate relative gaps milte hain.
    # Model ko short numeric percentages do. Final check original Decimal ratios se hoga.
    percentages = {key: float(f"{Decimal(value) * 100:.6f}") for key, value in gaps.items()}
    payload = {  # Ollama ki generation request banate hain.
        "model": MODEL,  # Installed model choose karo.
        "stream": False,  # Ek complete JSON response chahiye.
        "options": {"temperature": 0, "num_predict": 96},  # Randomness aur output length limit karo.
        "prompt": (
            'Compare these numeric percentages. Choose the LARGEST number. '
            'For ties use the first listed key. Return only {"focus":"<key>"}. '
            + json.dumps(percentages, allow_nan=False)
        ),
        "format": {  # Model ka answer ek constrained JSON object hona chahiye.
            "type": "object", "required": ["focus"], "additionalProperties": False,
            "properties": {"focus": {"type": "string", "enum": list(gaps)}},  # Sirf unmet goals.
        },
    }
    conn = HTTPConnection("127.0.0.1", 11434, timeout=20)  # Loopback only, socket timeout 20 seconds.
    try:  # Failure par bhi connection close karenge.
        conn.request("POST", "/api/generate", json.dumps(payload), {"Content-Type": "application/json"})
        response = conn.getresponse()  # Local server ka reply padho.
        raw = response.read(65537)  # Oversized response detect karne ke liye ek extra byte padho.
        if len(raw) > 65536:
            raise ValueError("Ollama response exceeds 64 KiB.")
        if response.status != 200:  # HTTP code aur Ollama ka error debug mode mein dikhega.
            try:
                body = json.loads(raw)
                detail = body.get("error") if isinstance(body, dict) else None
            except ValueError:
                detail = None
            raise ValueError(f"HTTP {response.status}: {str(detail or 'Ollama request failed')[:180]}")
        try:
            data = json.loads(raw)  # Outer API response decode karo.
        except ValueError as error:
            raise ValueError("Ollama returned invalid outer JSON.") from error
        if not isinstance(data, dict):
            raise ValueError("Expected an Ollama response object.")
        if data.get("done") is not True or data.get("done_reason") == "length":
            raise ValueError(f"Incomplete reply. done_reason={data.get('done_reason')!r}")
        text = data.get("response")  # Model ka inner JSON string nikalo.
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Missing or empty model response.")
        try:
            return json.loads(text)  # Model ka answer parse karo.
        except ValueError as error:
            raise ValueError("Model response is not valid JSON.") from error
    finally:
        conn.close()  # Success aur error dono cases mein socket band karo.


def brief(report, local=False, *, debug=False):  # Default mein fast Python rules use hote hain.
    if report.get("status") != "COMPLETED":  # Pending ya blocked run ko aage nahi badhana.
        return {"mode": "SKIPPED", "reason": "Workflow incomplete"}
    metrics = report["evaluation_results"]["metrics"]  # Evaluator hi numbers ka source hai.
    gaps = {}  # Alag units ko comparable banane ke liye ratios store karo.
    for name in TIPS:  # Fixed order se ties consistently resolve hote hain.
        item = metrics[name]  # Ek metric ke target aur gap nikalo.
        target, gap = Decimal(item["target"]), Decimal(item["gap"])  # Strings ko numbers banao.
        if target <= 0 or gap < 0 or item["met"] is not (gap == 0):  # Undefined ratio ya inconsistent data.
            raise ValueError("Check evaluator values before ranking.")
        if gap > 0:  # Sirf unmet goals rank karo.
            gaps[name] = gap / target  # Example: 30 / 15 = 2, yaani 200% above limit.
    if not gaps:  # Sab goals meet hue toh model ki zarurat nahi hai.
        return {"mode": "RULES", "focus": None, "text": "Teeno targets meet hue hain."}

    start = perf_counter()  # Python ranking ka timer shuru karo.
    focus = max(gaps, key=gaps.get)  # Sabse bada relative gap choose karo.
    rules_ms = round((perf_counter() - start) * 1000, 4)  # Sirf ranking ka time.
    trace = {"mode": "RULES", "focus": focus, "rules_ms": rules_ms}  # Default result ready rakho.
    if local:  # Model explicitly request hone par hi call hoga.
        if debug:  # Python ki verified priority model call se pehle dikhao.
            print("[DEBUG] Expected priority:", focus, file=sys.stderr)
        start = perf_counter()  # Local model ki latency alag measure karo.
        trace["model"] = MODEL  # Comparison ke liye model name rakho.
        try:
            answer = ask_local({k: str(v) for k, v in gaps.items()})  # Decimal ko JSON-friendly string banao.
            if debug:  # Debug preview ko short rakho aur control characters escape karo.
                print("[DEBUG] Model response:", ascii(answer)[:240], file=sys.stderr)
            if answer != {"focus": focus}:  # Extra instructions aur wrong choices reject karo.
                raise ValueError("Answer mismatch")
            trace["mode"] = "LOCAL_VERIFIED"  # Model aur Python agree karte hain.
        except (OSError, HTTPException, ValueError, KeyError, TypeError) as exc:
            if debug:  # Failure ka exact reason sirf explicit debug mode mein dikhao.
                print("[DEBUG] Error type:", type(exc).__name__, file=sys.stderr)
                print("[DEBUG] Error message:", ascii(str(exc))[:300], file=sys.stderr)
            trace.update(mode="RULES_FALLBACK", reason=type(exc).__name__)  # Raw model text display mat karo.
        trace["model_ms"] = round((perf_counter() - start) * 1000, 2)  # Failed call ka time bhi record karo.
    trace["text"] = TIPS[focus].format(gap=metrics[focus]["gap"])  # Verified gap se Hinglish message banao.
    return trace  # Workflow ki original state modify nahi hoti.


if __name__ == "__main__":  # Import ke time CLI run nahi hogi.
    parser = argparse.ArgumentParser()  # Terminal options define karo.
    parser.add_argument("--local", action="store_true")  # Ollama ko opt in karo.
    parser.add_argument("--debug", action="store_true")  # Diagnostic messages enable karo.
    parser.add_argument("--run-id", type=UUID)  # Existing run resume karna optional hai.
    args = parser.parse_args()  # User ke arguments padho.
    if args.run_id:  # Explicit resume par existing supervisor approval check karega.
        from workflows.supervisor import supervisor  # Step 68 ka compiled graph.
        report = supervisor.invoke({"run_id": str(args.run_id)})  # Approved run par simulation ho sakti hai.
    else:  # Default preview mein approval aur simulation dono skip hote hain.
        from agents.diagnosis import diagnose  # Current synthetic summaries fetch karo.
        from agents.evaluator import evaluate  # Existing evaluator reuse karo.
        from agents.state import create_initial_state  # Diagnosis ka starting state lo.
        state = create_initial_state("Preview current synthetic business metrics.")  # Fresh state banao.
        state.update(asyncio.run(diagnose(state)))  # MCP se latest synthetic metrics padho.
        report = {"status": "COMPLETED", **evaluate(state)}  # Sirf preview evaluation complete hui.
    print(json.dumps({"source": "supervisor" if args.run_id else "preview",
                      "status": report["status"], "message": report.get("message"),
                      "brief": brief(report, args.local, debug=args.debug)}, indent=2))  # Readable report dikhao.
