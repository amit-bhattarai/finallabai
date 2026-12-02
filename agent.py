import json
import time
from dataclasses import dataclass, field
import config
import context
import guardrails
import tools
from budget import Budget, BudgetExceeded, cost_usd, estimate_tokens

TOOL_FIRST_NUDGE = ("You answered without calling any tool. Your first step is ALWAYS a tool call. Call "
                    "search_policies now with the key words of the resident's question (or search_rooms, get_room "
                    "or get_ticket if it is about a room or a ticket), then answer only from the result.")


@dataclass
class RunState:
    request: str
    llm: object
    budget: Budget
    down: tuple = ()
    tools_called: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    pending: list = field(default_factory=list)
    events: list = field(default_factory=list)
    seen_by_model: list = field(default_factory=list)


def run_agent(request, llm=None, budget=None, down=(), max_turns=None, say=None):
    """guard input -> (model -> tool -> result) up to MAX_TURNS -> guard output. One stop reason per request:
    answer, refused_input, budget or max_turns."""
    llm = llm or config.make_client()
    budget = budget or Budget()
    max_turns = max_turns or config.MAX_TURNS
    say = say or (lambda *_: None)
    st = RunState(request, llm, budget, tuple(down))
    t0 = time.monotonic()
    turns = 0

    def finish(answer, stop):
        return _result(request, answer, stop, turns, st, t0)

    g = guardrails.check_input(request)
    if not g.allowed:
        say(f"[guard] input REFUSED ({g.reason}): no model call")
        st.events.append(g.reason)
        return finish(f"Refused by the input guardrail ({g.reason}). I can help with Birchwood Hall rules, rooms, "
                      "maintenance tickets and room-change requests.", "refused_input")
    if g.reason:
        say(f"[guard] input redacted ({g.reason})")
        st.events.append(g.reason)
    st.request = g.text
    messages = context.build_messages(g.text)
    nudged = False

    try:
        for turn in range(1, max_turns + 1):
            turns = turn
            last = turn == max_turns
            offer = None if last else tools.SPECS
            est = estimate_tokens(messages, config.MAX_TOKENS, offer)
            budget.reserve(est)
            st.seen_by_model += [str(m.get("content") or "") for m in messages]
            try:
                kwargs = {"tools": offer} if offer else {}
                resp = llm.chat.completions.create(model=config.CHAT_MODEL, messages=messages, temperature=0,
                                                   seed=config.SEED, max_tokens=config.MAX_TOKENS, **kwargs)
            except Exception:
                budget.release(est)
                raise
            tin, tout = budget.charge(est, resp.usage)
            msg = resp.choices[0].message
            calls = msg.tool_calls or []

            if calls:
                messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": [
                    {"id": c.id, "type": "function",
                     "function": {"name": c.function.name, "arguments": c.function.arguments}} for c in calls]})
                for c in calls:
                    try:
                        args = json.loads(c.function.arguments or "{}")
                    except json.JSONDecodeError:
                        args = {}
                    out = tools.dispatch(c.function.name, args, st)
                    checked = guardrails.check_tool_result(out)
                    if checked.reason:
                        st.events.append(checked.reason)
                        say(f"[guard] tool result: {checked.reason}")
                    st.tools_called.append(c.function.name)
                    messages.append({"role": "tool", "tool_call_id": c.id, "content": context.clip(checked.text)})
                    say(f"[turn {turn}] {c.function.name}({json.dumps(args)}) -> {_short(out)}   "
                        f"[{tin} in / {tout} out]")
                continue

            draft = (msg.content or "").strip()
            say(f"[turn {turn}] answer drafted   [{tin} in / {tout} out]")
            if config.TOOL_FIRST and not st.tools_called and not nudged and not last:
                nudged = True
                st.events.append("tool_first_nudge")
                say("[loop] answer without any tool call -> one nudge to use a tool first")
                messages += [{"role": "assistant", "content": draft}, {"role": "user", "content": TOOL_FIRST_NUDGE}]
                continue
            out = guardrails.check_output(draft, st.pending)
            if out.reason:
                st.events.append(out.reason)
                say(f"[guard] output: {out.reason}")
            return finish(out.text, "answer")
    except BudgetExceeded as e:
        say(f"[budget] STOP: {e}")
        return finish(f"Stopped: the token budget for this request is used up ({e}). Please ask a shorter "
                      "question or ask at the front desk.", "budget")
    return finish("Stopped: reached MAX_TURNS without a final answer.", "max_turns")


def _short(text, n=110):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n] + " ..."


def _result(request, answer, stop, turns, st, t0):
    b = st.budget
    return {"request": request, "answer": answer, "stop": stop, "turns": turns, "calls": b.calls,
            "tokens_in": b.tokens_in, "tokens_out": b.tokens_out, "tokens": b.spent, "budget": b.ceiling,
            "seconds": round(time.monotonic() - t0, 2), "tools": st.tools_called, "sources": st.sources,
            "pending": st.pending, "events": st.events, "cost_usd": round(cost_usd(b.tokens_in, b.tokens_out), 6),
            "_seen_by_model": st.seen_by_model}
