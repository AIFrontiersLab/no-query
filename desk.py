"""Evaluate a batch of tickets and return cited engineering evidence."""

import argparse
import json
from pathlib import Path
import sys

from demo import decide
from evidence import Index

ROOT = Path(__file__).resolve().parent


def read_json(path):
    def reject_constant(value):
        raise ValueError(f"invalid JSON constant {value}")

    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)


def evaluate(requests, folder, limit):
    if not isinstance(requests, list) or not requests:
        raise ValueError("expected a nonempty array of tickets")
    policy = read_json(ROOT / "policy.json")
    if policy != {"guard": "required-input", "field": "input_present",
                  "operation": "query a document index", "recovery": "request missing input"}:
        raise ValueError("unexpected lesson policy")
    index = None
    results = []
    for number, request in enumerate(requests, 1):
        if not isinstance(request, dict):
            raise ValueError(f"ticket {number} must be an object")
        result = {"ticket": number, **decide(request, policy)}
        if result["decision"] == "allow":
            if index is None:
                index = Index(folder)
            result.update(index.search(request["input"], limit))
        results.append(result)
    return results


def summary(results):
    for result in results:
        prefix = f"#{result['ticket']} {result['decision']}"
        if result["decision"] == "block":
            yield f"{prefix} | {result['next']}"
            continue
        yield f"{prefix} | showing {len(result['hits'])} of {result['total']} sections"
        for hit in result["hits"]:
            yield f"  {hit['source']}:{hit['line']} [{hit['score']}] {hit['heading']}"
            yield f"    {hit['quote']}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tickets", type=Path, help="JSON array of ticket objects")
    parser.add_argument("--books", type=Path, default=ROOT / "runbooks")
    parser.add_argument("--limit", type=int, default=3, help="sections per ticket (default 3)")
    parser.add_argument("--json", action="store_true", help="include terms and file digests")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    try:
        results = evaluate(read_json(args.tickets), args.books, args.limit)
        print(json.dumps(results, indent=2) if args.json else "\n".join(summary(results)))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"desk: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
