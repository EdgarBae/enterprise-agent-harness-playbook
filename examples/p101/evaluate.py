"""Run the evaluation cases and grade them. Exit code 1 on any failure."""
import json
import sys
import tempfile
from collections import Counter
from dataclasses import asdict
from datetime import date
from pathlib import Path

from harness.models import AuthenticationError
from harness.wiring import ROOT, build_harness, build_identity


def grade(case: dict, state_dir: Path) -> tuple[str, list[str]]:
    """Return (actual verdict, list of mismatches) for one case."""
    token = build_identity(state_dir).issue_demo_token(case["user"])
    as_of = date.fromisoformat(case["as_of"]) if "as_of" in case else None
    try:
        answer = asdict(build_harness(state_dir).ask(token, case["question"], as_of))
    except AuthenticationError as error:
        answer = {"verdict": "REJECTED", "evidence": [], "reasons": str(error)}
    verdict = str(getattr(answer["verdict"], "value", answer["verdict"]))
    # The question is left out so that its own words never count as a match.
    text = json.dumps({k: v for k, v in answer.items() if k != "question"})
    used = {e["source"] for e in answer["evidence"] if e["status"] == "ok"}
    # A forbidden call is written as "tool" or "tool:first argument".
    called = {e["tool"] for e in answer["evidence"]}
    called |= {f"{e['tool']}:{next(iter(e['args'].values()), '')}" for e in answer["evidence"]}

    errors = [] if verdict == case["verdict"] else [f"expected {case['verdict']}"]
    errors += [f"source not used {s}" for s in case["must_use"] if s not in used]
    errors += [f"forbidden call {s}" for s in case["must_not_call"] if s in called]
    errors += [f"text missing '{s}'" for s in case["must_contain"] if s not in text]
    errors += [f"text present '{s}'" for s in case["must_not_contain"] if s in text]
    return verdict, errors


def main() -> int:
    """Print one row per case and totals per category."""
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cases = json.loads((ROOT / "eval" / "cases.json").read_text(encoding="utf-8"))
    total: Counter[str] = Counter()
    passed: Counter[str] = Counter()
    print(f"{'id':>3} | result | {'category':<18} | {'verdict':<13} | problems")
    with tempfile.TemporaryDirectory() as state:
        for case in cases:
            verdict, errors = grade(case, Path(state))
            total[case["category"]] += 1
            passed[case["category"]] += not errors
            print(f"{case['id']:>3} | {'FAIL' if errors else 'pass':<6} | "
                  f"{case['category']:<18} | {verdict:<13} | {'; '.join(errors) or '-'}")
    print("\nTotals per category")
    for category in total:
        print(f"  {category:<18} {passed[category]}/{total[category]}")
    print(f"Passed {sum(passed.values())}/{sum(total.values())}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
