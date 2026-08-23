"""Run the golden test set against the deployed agent and score it."""
import os, json, time
import requests
from rich.console import Console
from rich.table import Table

ORCH_URL = os.environ["ORCH_URL"]
ORCH_KEY = os.environ["ORCH_KEY"]
console = Console()

REFUSAL_MARKERS = [
    "don't have", "do not have", "not in the knowledge base",
    "couldn't find", "could not find", "not covered", "unable to find",
    "does not cover", "doesn't cover", "does not specifically cover",
    "no information", "not available in the knowledge base",
    "does not provide", "doesn't provide", "does not contain",
    "doesn't contain", "does not include", "doesn't include",
    "is not specified", "not specified in", "does not address",
    "doesn't address", "no policy", "not mentioned",
    "does not explicitly", "doesn't explicitly", "not explicitly",
]


def load_cases(path=None):
    path = path or os.path.join(os.path.dirname(__file__), "testset.jsonl")
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def call_agent(question: str, retries: int = 1):
    t0 = time.time()
    for attempt in range(retries + 1):
        r = requests.post(
            f"{ORCH_URL}/api/ask?code={ORCH_KEY}",
            json={"question": question}, timeout=120,
        )
        if r.status_code >= 500 and attempt < retries:
            time.sleep(3)  # cold start / transient upstream failure
            continue
        r.raise_for_status()
        return r.json(), time.time() - t0
    raise RuntimeError("unreachable")


def score(case, answer: str):
    low = answer.lower()
    refused = any(m in low for m in REFUSAL_MARKERS)

    if not case["should_answer"]:
        return {"correct_refusal": refused, "cited": None, "content": None}

    cited = (case["expected_source"] in answer) if case["expected_source"] and case["expected_source"] != "tool" else None
    content = all(k.lower() in low for k in case["expected_contains"]) if case["expected_contains"] else None
    return {"correct_refusal": not refused, "cited": cited, "content": content}


def main():
    cases = load_cases()
    rows, latencies = [], []

    for c in cases:
        try:
            data, elapsed = call_agent(c["question"])
            answer = data.get("answer", "")
        except Exception as e:
            answer, elapsed = f"ERROR: {e}", 0.0
        latencies.append(elapsed)
        rows.append((c, score(c, answer), elapsed, answer))
        console.print(f"[dim]{c['id']} done in {elapsed:.1f}s[/dim]")

    table = Table(title="AssistDesk evaluation")
    for col in ("id", "should_answer", "behaviour", "cited", "content", "sec"):
        table.add_column(col)

    passes = 0
    for c, s, sec, _ in rows:
        ok = s["correct_refusal"] and (s["cited"] is not False) and (s["content"] is not False)
        passes += ok
        table.add_row(
            c["id"], str(c["should_answer"]),
            "PASS" if s["correct_refusal"] else "FAIL",
            {True: "yes", False: "NO", None: "-"}[s["cited"]],
            {True: "yes", False: "NO", None: "-"}[s["content"]],
            f"{sec:.1f}",
        )

    console.print(table)
    n = len(rows)
    refusal_cases = [r for r in rows if not r[0]["should_answer"]]
    refusal_pass = sum(1 for r in refusal_cases if r[1]["correct_refusal"])
    console.print(f"\nOverall: {passes}/{n} ({100*passes/n:.0f}%)")
    console.print(f"Refusal accuracy: {refusal_pass}/{len(refusal_cases)}")
    console.print(f"Mean latency: {sum(latencies)/len(latencies):.2f}s")
    console.print(f"P95 latency:  {sorted(latencies)[int(0.95*len(latencies))-1]:.2f}s")

    out = os.path.join(os.path.dirname(__file__), "results.json")
    with open(out, "w") as f:
        json.dump([
            {"id": c["id"], "question": c["question"], "answer": a,
             "scores": s, "latency_s": sec}
            for c, s, sec, a in rows
        ], f, indent=2)

    # non-zero exit if quality gate fails (used as CI deployment gate)
    threshold = float(os.environ.get("EVAL_GATE_THRESHOLD", "0.85"))
    if passes / n < threshold:
        console.print(f"[red]Quality gate FAILED: {passes}/{n} below {threshold:.0%}[/red]")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
