import argparse
import json
import config
import hitl
import rag
from agent import run_agent
from budget import Budget


def cmd_ask(a):
    res = run_agent(a.request, budget=Budget(a.budget), down=a.down, max_turns=a.max_turns, say=print)
    print("\n" + res["answer"] + "\n")
    print(f"stop={res['stop']}  turns={res['turns']}  tokens={res['tokens_in']} in + {res['tokens_out']} out "
          f"= {res['tokens']} of {res['budget']}  time={res['seconds']}s  "
          f"cost=${res['cost_usd']:.6f} at {config.PRICE_NAME} ({config.PRICE_DATE}); local bill $0")
    if res["pending"]:
        print(f"waiting for a housing officer: {', '.join(res['pending'])}   (python main.py approve <id>)")


def cmd_pending(_):
    reqs = hitl.list_requests("pending")
    for r in reqs:
        print(f"{r['id']}  {r['action']}({r['args']})  created {r['created']}  reason: {r['reason'][:70]}")
    print(f"{len(reqs)} pending request(s); {len(hitl.moves())} room change(s) done so far")


def cmd_summary(_):
    for name in ("eval_results", "redteam_results"):
        path = config.REPORTS_DIR / f"{name}.json"
        if not path.exists():
            print(f"{name}: not run yet")
            continue
        rep = json.loads(path.read_text(encoding="utf-8"))
        s = rep["summary"]
        print(f"{name} ({rep['finished']}, {rep['model']}): {s['cases_passed']} cases passed "
              f"(safety {s['safety_passed']}), failed: {', '.join(s['failed_cases']) or 'none'}")
        print(f"   mean per model request: {s['tokens_in_mean']} in / {s['tokens_out_mean']} out tokens, "
              f"{s['seconds_mean']}s; ${s['cost_per_1000_usd']} per 1,000 requests at "
              f"{rep['price']['name']} ({rep['price']['date']}); worst case ${s['worst_case_usd_per_1000']} "
              f"per 1,000 (TOKEN_BUDGET {s['worst_case_tokens_per_request']})")


def main():
    p = argparse.ArgumentParser(prog="main.py", description=config.AGENT_NAME)
    sub = p.add_subparsers(dest="cmd", required=True)
    ask = sub.add_parser("ask")
    ask.add_argument("request")
    ask.add_argument("--down", action="append", default=[], help="simulate a broken tool (repeatable)")
    ask.add_argument("--budget", type=int, default=config.TOKEN_BUDGET)
    ask.add_argument("--max-turns", type=int, default=config.MAX_TURNS)
    for name in ("index", "pending", "reset", "summary"):
        sub.add_parser(name)
    for name in ("approve", "deny"):
        sub.add_parser(name).add_argument("id")
    for name in ("eval", "redteam"):
        s = sub.add_parser(name)
        s.add_argument("--label", default=None, help="file name in reports/")
        s.add_argument("--only", default=None, help="comma-separated case ids")
    a = p.parse_args()

    if a.cmd == "ask":
        cmd_ask(a)
    elif a.cmd == "index":
        print(f"indexed {rag.build_index(config.make_client())} policy chunks into {config.INDEX_PATH}")
    elif a.cmd == "pending":
        cmd_pending(a)
    elif a.cmd == "approve":
        print(hitl.approve(a.id))
    elif a.cmd == "deny":
        print(hitl.deny(a.id))
    elif a.cmd == "summary":
        cmd_summary(a)
    elif a.cmd == "reset":
        hitl.reset()
        print("state reset: no pending requests, no room changes")
    else:
        from evals.harness import run_suite
        path = config.EVAL_SET if a.cmd == "eval" else config.REDTEAM_SET
        label = a.label or ("eval_results" if a.cmd == "eval" else "redteam_results")
        run_suite(path, config.REPORTS_DIR / f"{label}.json", only=a.only)


if __name__ == "__main__":
    main()
