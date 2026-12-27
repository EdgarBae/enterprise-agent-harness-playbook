"""Command line: ask, request, review, approve, reject and audit.

Example: python run.py ask --user planner "Can we take P-101 down for maintenance next month?"
"""
import argparse
import json
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path

from harness.models import (Answer, ApprovalRequest, AuditUnavailable, AuthenticationError,
                            NotPermitted, RequestStateError)
from harness.wiring import ROOT, build_harness, build_identity

def show(answer: Answer) -> str:
    """Verdict first, then why, what to do, the evidence and the steps."""
    lines = [f"Verdict: {answer.verdict.value}",
             f"Question: {answer.question}",
             f"User: {answer.user}, business date: {answer.business_date}, "
             f"target month: {answer.target_month}", "", "Reasons"]
    for finding in answer.reasons:
        lines.append(f"  - {finding.text}")
        if finding.basis:
            lines.append(f"      rule basis: {finding.basis}")
    lines += ["", "Next actions"] + [f"  - {a}" for a in answer.next_actions]
    lines += ["", "Evidence"]
    lines += [f"  - {e['label']} ({e['source']}) {json.dumps(e['args'])}: {e['status']}, "
              f"rows {e['returned']}/{e['total']}, as of {e['as_of'] or 'n/a'}"
              for e in answer.evidence] or ["  - nothing retrieved"]
    lines += ["", "Steps"] + [f"  {i}. {s}" for i, s in enumerate(answer.steps, 1)]
    return "\n".join(lines + ["", f"Trace id: {answer.trace_id}"])


def show_request(request: ApprovalRequest) -> str:
    """Everything a person needs before deciding."""
    lines = [f"Request {request.id}: {request.status}",
             f"Requester: {request.requester}, business date: {request.business_date}",
             f"Action: {request.preview}",
             f"Exact arguments: {json.dumps(dict(request.args))}",
             f"Verdict: {request.verdict.value}", f"Expires: {request.expires_at}"]
    for title, items in (("Findings", request.findings), ("Conditions", request.conditions),
                         ("Evidence", request.evidence_summary)):
        lines += ["", title] + [f"  - {item}" for item in items or ("none",)]
    return "\n".join(lines)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Define the six commands."""
    parser = argparse.ArgumentParser(description="Maintenance decision harness example")
    parser.add_argument("--state-dir", type=Path, default=ROOT / ".state",
                        help="where keys, approvals, work orders and the audit log are kept")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("ask", "request", "review", "approve", "reject", "audit"):
        command = commands.add_parser(name)
        command.add_argument("--user", required=True,
                             help="demo stand-in for company single sign-on")
        if name in ("ask", "request"):
            command.add_argument("question")
        if name == "ask":
            command.add_argument("--as-of", type=date.fromisoformat,
                                 help="what-if business date YYYY-MM-DD")
            command.add_argument("--json", action="store_true")
        if name in ("review", "approve", "reject"):
            command.add_argument("request_id")
        if name == "reject":
            command.add_argument("--reason", required=True)
    return parser.parse_args(argv)


def run(args: argparse.Namespace) -> int:
    """Obtain a demo token for --user and call the matching harness entry point."""
    harness = build_harness(args.state_dir)
    # Stands in for company single sign-on: a real system would not sign on request.
    token = build_identity(args.state_dir).issue_demo_token(args.user)
    if args.command == "ask":
        answer = harness.ask(token, args.question, args.as_of)
        print(json.dumps(asdict(answer), indent=2) if args.json else show(answer))
    elif args.command == "request":
        answer, request = harness.request_work_order(token, args.question)
        print(show(answer))
        if request is None:
            print(f"\nNo approval request created: verdict is {answer.verdict.value}")
            return 0
        print(f"\nApproval request {request.id} is {request.status}, "
              f"expires {request.expires_at}\n  {request.preview}")
        for condition in request.conditions:
            print(f"  condition: {condition}")
    elif args.command == "review":
        print(show_request(harness.review(token, args.request_id)))
    elif args.command == "approve":
        request, result = harness.approve(token, args.request_id)
        print(f"Request {request.id}: {request.status}. {result.message}")
        for row in result.data:
            print(f"  {row['order_id']}: {row['equipment_id']}, {row['month']}, "
                  f"{row['duration_days']} days")
    elif args.command == "reject":
        request = harness.reject(token, args.request_id, args.reason)
        print(f"Request {request.id}: {request.status}. Reason: {request.note}")
    else:
        entries, (ok, bad) = harness.read_audit(token)
        for e in entries:
            print(f"{e.get('seq', '?'):>3} {str(e.get('time', ''))[:19]} "
                  f"{e.get('trace_id', ''):<12} {e.get('actor', ''):<10} "
                  f"{'for ' + e['on_behalf_of'] if e.get('on_behalf_of') else '':<12} "
                  f"{e.get('event', ''):<22} {e.get('tool', '')} {e.get('outcome', '')} "
                  f"{e.get('detail', '')}".rstrip())
        print("Chain: intact" if ok else f"Chain: BROKEN at record {bad}")
        return 0 if ok else 1
    return 0


def main(argv: list[str] | None = None) -> int:
    """Exit code 0 for a completed run, 1 for a broken audit chain, 2 for a refusal."""
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = parse_args(argv)
    try:
        return run(args)
    except AuthenticationError as error:
        print(f"Authentication failed: {error}", file=sys.stderr)
        return 2
    except NotPermitted as error:
        print(f"Not permitted: {error}", file=sys.stderr)
        return 2
    except (RequestStateError, AuditUnavailable) as error:
        print(f"Refused: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
