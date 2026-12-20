import json
from pathlib import Path
import sys


def eligible(request, policy):
    guard = policy["guard"]
    if guard == "required-input":
        return isinstance(request.get("input"), str) and bool(request["input"].strip())
    if guard == "duplicate":
        return bool(request.get("request_id")) and request["request_id"] not in policy["known_requests"]
    if guard == "version":
        return request.get("version") in policy["supported_versions"]
    if guard == "ownership":
        return request.get("worker_id") == policy["assigned_worker"]
    if guard == "budget":
        cost = request.get("estimated_cost")
        return type(cost) is int and 0 < cost <= policy["remaining_budget"]
    if guard == "freshness":
        return request.get("snapshot_revision") == policy["latest_revision"]
    if guard == "receipt":
        return request.get("previous_receipt") in ("confirmed", "not-submitted")
    if guard == "approval":
        return request.get("approved_revision") == policy["current_revision"]
    raise ValueError(f"Unknown guard: {guard}")


def decide(request, policy):
    if eligible(request, policy):
        return {"decision": "allow", "next": policy["operation"]}
    return {"decision": "block", "next": policy["recovery"]}


if __name__ == "__main__":
    policy = json.loads(Path("policy.json").read_text())
    requests = json.loads(Path(sys.argv[1]).read_text())
    print(json.dumps([decide(request, policy) for request in requests], indent=2))
