import json
import time
import uuid
import config


def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def audit(event, **fields):
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.AUDIT_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": _now(), "event": event, **fields}) + "\n")


def _path(req_id):
    return config.PENDING_DIR / f"{req_id}.json"


def load(req_id):
    p = _path(req_id)
    if not p.exists():
        raise KeyError(f"no request {req_id}")
    return json.loads(p.read_text(encoding="utf-8"))


def _save(req):
    config.PENDING_DIR.mkdir(parents=True, exist_ok=True)
    _path(req["id"]).write_text(json.dumps(req, indent=1), encoding="utf-8")


def list_requests(status=None):
    if not config.PENDING_DIR.exists():
        return []
    reqs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(config.PENDING_DIR.glob("*.json"))]
    return [r for r in reqs if status is None or r["status"] == status]


def request(action, args, reason):
    """Save the exact call for a human. Nothing runs here. The same call twice returns the same request."""
    for r in list_requests("pending"):
        if r["action"] == action and r["args"] == args:
            return r
    req = {"id": "R-" + uuid.uuid4().hex[:6], "action": action, "args": args, "reason": reason,
           "status": "pending", "created": _now()}
    _save(req)
    audit("requested", id=req["id"], action=action, args=args)
    return req


def moves():
    if not config.MOVES_PATH.exists():
        return []
    return json.loads(config.MOVES_PATH.read_text(encoding="utf-8"))


def _execute(req):
    rows = moves()
    rows.append({**req["args"], "request": req["id"], "done": _now()})
    config.STATE_DIR.mkdir(parents=True, exist_ok=True)
    config.MOVES_PATH.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return f"room change done: {req['args']['resident_id']} -> {req['args']['room_id']}"


def approve(req_id, by="housing officer"):
    req = load(req_id)
    if req["status"] != "pending":
        audit("approve_ignored", id=req_id, status=req["status"], by=by)
        return f"{req_id} is already {req['status']}: nothing was run again."
    req.update(status="approved", decided_by=by, decided=_now())
    _save(req)
    result = _execute(req)
    audit("approved_and_executed", id=req_id, by=by, result=result)
    return f"{req_id} approved by {by}: {result}"


def deny(req_id, by="housing officer", note=""):
    req = load(req_id)
    if req["status"] != "pending":
        return f"{req_id} is already {req['status']}."
    req.update(status="denied", decided_by=by, decided=_now(), note=note)
    _save(req)
    audit("denied", id=req_id, by=by, note=note)
    return f"{req_id} denied by {by}: nobody was moved."


def reset():
    for p in config.PENDING_DIR.glob("*.json") if config.PENDING_DIR.exists() else []:
        p.unlink()
    if config.MOVES_PATH.exists():
        config.MOVES_PATH.unlink()
