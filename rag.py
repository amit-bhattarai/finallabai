import json
import math
import config


def chunk_docs(docs_dir=config.DOCS_DIR):
    """One chunk per '## ' section, id = file#section number, e.g. guests.md#1."""
    chunks = []
    for path in sorted(docs_dir.glob("*.md")):
        title, sections = "", []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
            elif line.startswith("## "):
                sections.append([line[3:].strip(), []])
            elif line.strip() and sections:
                sections[-1][1].append(line.strip())
        for n, (heading, body) in enumerate(sections, 1):
            chunks.append({"id": f"{path.name}#{n}", "text": f"{title}. {heading}: {' '.join(body)}"})
    return chunks


def embed(llm, texts):
    resp = llm.embeddings.create(model=config.EMBED_MODEL, input=texts)
    used = getattr(getattr(resp, "usage", None), "prompt_tokens", 0) or sum(len(t) // 4 for t in texts)
    return [d.embedding for d in resp.data], used


def build_index(llm, path=config.INDEX_PATH):
    chunks = chunk_docs()
    vectors, _ = embed(llm, [config.DOC_PREFIX + c["text"] for c in chunks])
    for c, v in zip(chunks, vectors):
        c["vector"] = v
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"model": config.EMBED_MODEL, "chunks": chunks}), encoding="utf-8")
    return len(chunks)


def load_index(path=None):
    path = path or config.INDEX_PATH
    if not path.exists():
        raise FileNotFoundError("no policy index yet: run `python main.py index` first")
    return json.loads(path.read_text(encoding="utf-8"))["chunks"]


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) or 1.0)


def search(llm, query, k=config.RAG_TOP_K, min_similarity=config.RAG_MIN_SIMILARITY):
    (qvec,), used = embed(llm, [config.QUERY_PREFIX + query])
    scored = sorted(((cosine(qvec, c["vector"]), c) for c in load_index()), key=lambda p: p[0], reverse=True)
    return [(c["id"], round(s, 3), c["text"]) for s, c in scored[:k] if s >= min_similarity], used
