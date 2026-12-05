import argparse
import json
import re
import statistics
import sys
import tempfile
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import config  # noqa: E402
from app.services import rag  # noqa: E402

CITATION_PATTERN = re.compile(r"\[[^\]]+#\d+\]")


def load_sample_docs() -> int:
    docs_dir = BACKEND_DIR / "sample_docs"
    total_chunks = 0
    for idx, doc_path in enumerate(sorted(docs_dir.glob("*.md")), start=1):
        text = doc_path.read_text(encoding="utf-8")
        total_chunks += rag.index_document(idx, doc_path.name, text)
    return total_chunks


def run_evaluation(retrieval_only: bool = False, delay_seconds: float = 4.0) -> dict:
    cases_path = Path(__file__).resolve().parent / "test_cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))

    results = []
    in_scope_total = 0
    retrieval_hits = 0
    false_escalations = 0
    cited_replies = 0
    out_of_scope_total = 0
    correct_escalations = 0
    latencies = []

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        original_dir = config.CHROMA_DIR
        config.CHROMA_DIR = tmp_dir
        rag.reset_chroma_client()

        try:
            total_chunks = load_sample_docs()
            print(f"Indexed sample_docs ({total_chunks} chunks). Running {len(cases)} cases...\n")

            for case in cases:
                query = f"{case['subject']}\n{case['description']}"
                retrieved = rag.retrieve_chunks(query)
                top_distance = retrieved[0]["distance"] if retrieved else 1.0
                retrieved_sources = [c["source"] for c in retrieved]

                if retrieval_only:
                    relevant = [
                        c for c in retrieved if c["distance"] <= config.RAG_DISTANCE_THRESHOLD
                    ]
                    escalated = len(relevant) == 0
                    draft_reply = ""
                    latency_ms = 0.0
                else:
                    # Polite pause between Gemini calls to stay within free-tier rate limits
                    if latencies:
                        time.sleep(delay_seconds)
                    try:
                        output = rag.generate_grounded_reply(case["subject"], case["description"])
                    except Exception as exc:
                        if "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc):
                            print("  Rate limit hit — waiting 20s and retrying...")
                            time.sleep(20)
                            output = rag.generate_grounded_reply(case["subject"], case["description"])
                        else:
                            raise
                    escalated = output["escalated"]
                    draft_reply = output["draft_reply"]
                    latency_ms = output["latency_ms"]
                    latencies.append(latency_ms)

                has_citation = bool(CITATION_PATTERN.search(draft_reply))

                if case["should_escalate"]:
                    out_of_scope_total += 1
                    passed = escalated is True
                    if passed:
                        correct_escalations += 1
                    hit = None
                else:
                    in_scope_total += 1
                    hit = case["expected_source"] in retrieved_sources
                    if hit:
                        retrieval_hits += 1
                    if escalated:
                        false_escalations += 1
                    if not escalated and has_citation:
                        cited_replies += 1
                    passed = hit and (not escalated) and (retrieval_only or has_citation)

                status_tag = "PASS" if passed else "FAIL"
                print(
                    f"[{status_tag}] Case #{case['id']:02d} | dist={top_distance:.3f} "
                    f"| escalated={str(escalated):5s} | expected_esc={str(case['should_escalate']):5s} "
                    f"| {case['subject']}"
                )

                results.append(
                    {
                        "id": case["id"],
                        "subject": case["subject"],
                        "expected_source": case["expected_source"],
                        "should_escalate": case["should_escalate"],
                        "top_distance": top_distance,
                        "retrieved_sources": retrieved_sources,
                        "retrieval_hit": hit,
                        "escalated": escalated,
                        "has_citation": has_citation,
                        "latency_ms": latency_ms,
                        "passed": passed,
                    }
                )
        finally:
            config.CHROMA_DIR = original_dir
            rag.reset_chroma_client()

    answered_in_scope = in_scope_total - false_escalations
    summary = {
        "mode": "retrieval_only" if retrieval_only else "full_rag",
        "model": config.GEMINI_MODEL,
        "distance_threshold": config.RAG_DISTANCE_THRESHOLD,
        "total_cases": len(cases),
        "retrieval_hit_rate_pct": round((retrieval_hits / in_scope_total) * 100, 1),
        "out_of_scope_escalation_accuracy_pct": round(
            (correct_escalations / out_of_scope_total) * 100, 1
        ),
        "false_escalation_rate_pct": round((false_escalations / in_scope_total) * 100, 1),
        "citation_rate_pct": (
            round((cited_replies / answered_in_scope) * 100, 1)
            if answered_in_scope and not retrieval_only
            else None
        ),
        "avg_latency_ms": round(statistics.mean(latencies), 1) if latencies else None,
        "p95_latency_ms": (
            round(sorted(latencies)[int(0.95 * (len(latencies) - 1))], 1)
            if latencies
            else None
        ),
        "cases": results,
    }

    out_path = Path(__file__).resolve().parent / "results.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n--- Evaluation Summary ---")
    print(f"Retrieval Hit Rate (Top-4):       {summary['retrieval_hit_rate_pct']}% ({retrieval_hits}/{in_scope_total})")
    print(f"Out-of-Scope Escalation Accuracy: {summary['out_of_scope_escalation_accuracy_pct']}% ({correct_escalations}/{out_of_scope_total})")
    print(f"False Escalation Rate:            {summary['false_escalation_rate_pct']}%")
    if not retrieval_only:
        print(f"Inline Citation Rate:             {summary['citation_rate_pct']}% ({cited_replies}/{answered_in_scope})")
        print(f"Avg / P95 Latency:                {summary['avg_latency_ms']} ms / {summary['p95_latency_ms']} ms")
    print(f"Saved report to: {out_path}")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrieval-only", action="store_true")
    parser.add_argument("--delay", type=float, default=4.0)
    args = parser.parse_args()
    run_evaluation(retrieval_only=args.retrieval_only, delay_seconds=args.delay)