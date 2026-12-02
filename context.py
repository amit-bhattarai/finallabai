import config


def load_soul(path=config.SOUL_PATH):
    return path.read_text(encoding="utf-8").strip()


def build_messages(request):
    return [{"role": "system", "content": load_soul()}, {"role": "user", "content": request}]


def clip(text, limit=config.MAX_TOOL_CHARS):
    text = str(text)
    return text if len(text) <= limit else text[:limit] + f"\n...[clipped {len(text) - limit} chars]"
