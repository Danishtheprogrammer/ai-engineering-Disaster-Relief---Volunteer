"""Run questions through the saved V2 service in a fresh process and write the envelopes to a results file.

Usage:
    python src/run_service_v2_cases.py --cases CASES.json --out RESULTS.json

CASES.json is a list of {"case_id": "...", "question": "..."}: V2 retrieves its own evidence from the public corpus.
The results file contains raw model output and the questions may be private: keep both in private storage and never commit them.
One warm-up call on a built-in practice question loads both models and is not part of the results.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_service_v2  # noqa: E402

WARMUP_QUESTION = "What does PPS stand for?"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cases", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    t0 = time.perf_counter()
    warm = ai_service_v2.query_ai_service_v2(WARMUP_QUESTION)
    warmup_seconds = round(time.perf_counter() - t0, 2)
    if warm["execution_status"] != "OK":
        print("service could not run the warm-up call:", warm["reason"])
        return 1
    results = [{"case_id": c["case_id"], "envelope": ai_service_v2.query_ai_service_v2(c["question"], keep_private=True)} for c in cases]
    Path(args.out).write_text(json.dumps({"service": ai_service_v2.describe(), "warmup_seconds": warmup_seconds, "results": results},
                                         ensure_ascii=False, indent=1), encoding="utf-8")
    called = sum(r["envelope"]["model_called"] for r in results)
    print(f"cases: {len(results)} | model called: {called} | warm-up: {warmup_seconds} s | wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
