import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config, context, tools  # noqa: E402

REQUEST = "How many nights a month can a guest stay over?"


def prompt_tokens(llm, messages, specs=None):
    kwargs = {"tools": specs} if specs else {}
    resp = llm.chat.completions.create(model=config.CHAT_MODEL, messages=messages, max_tokens=1, temperature=0,
                                       **kwargs)
    return resp.usage.prompt_tokens


def main():
    llm = config.make_client()
    with_soul = context.build_messages(REQUEST)
    bare = prompt_tokens(llm, [{"role": "user", "content": REQUEST}])
    soul = prompt_tokens(llm, with_soul)
    full = prompt_tokens(llm, with_soul, tools.SPECS)
    out = {"request": REQUEST, "request_only": bare, "with_soul": soul, "with_soul_and_tools": full,
           "soul_tokens": soul - bare, "tool_spec_tokens": full - soul, "fixed_overhead_per_call": full - bare,
           "soul_chars": len(context.load_soul())}
    path = config.REPORTS_DIR / "prompt_overhead.json"
    path.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    print(f"saved {path.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
