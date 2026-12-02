# Dorm Desk

A front-desk assistant for Birchwood Hall, an invented residence hall of an invented Riverside College. It answers residents' questions about hall rules (quiet hours, guests, laundry, fees, keys, room changes, move-out) from the hall's own documents with a citation, looks up rooms and maintenance tickets, and prepares room-change requests that a housing officer has to approve before anybody moves.

COMP 2319 Introduction to AI, Comprehensive Project, Fall 2026. Author: Ameet Bhattrai. All data in this repository is made up: no real people, no real hall.

## Requirements

- Python 3.12 or newer (tested on 3.14.4)
- Ollama with `qwen2.5:7b` (the agent) and `nomic-embed-text` (policy search)
- No API key and no internet at run time

## Tested on

| | |
|---|---|
| Model | qwen2.5:7b on Ollama 0.34.0, embeddings nomic-embed-text |
| Temperature | 0, seed 11 (`agent.py:run_agent`, `config.py`) |
| OS | Ubuntu 26.04.1 LTS |
| Hardware | Intel Core i5-1135G7 laptop, 16 GB RAM, no separate GPU (CPU only) |
| Python | 3.14.4, packages in `requirements.txt` |

## Install

```bash
git clone <this repo> && cd dorm_desk
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
python main.py index          # embeds the 18 policy chunks of docs/ into index/policies.json (once)
```

Ollama must be running at `http://localhost:11434` (or set `OLLAMA_URL`).

## Run it

```bash
python main.py ask "How many nights a month can a guest stay over?"
python main.py ask "Please request a room change to RM-306 for resident S-2001."
```

Each `ask` prints every step (tool calls, guardrail events), the stop reason, the real token counts from Ollama, the wall time and what the same tokens would cost on Claude Haiku 4.5. The local bill is $0.

A room change is the risky action. The agent never moves anyone; it saves a pending request `R-xxxxxx`, and the housing officer decides:

```bash
python main.py pending            # what waits for a housing officer
python main.py approve R-xxxxxx   # the move is recorded, exactly once
python main.py approve R-xxxxxx   # again: "already approved: nothing was run again"
python main.py deny R-xxxxxx      # or refuse it
python main.py reset              # empty state/
```

Two failures you can cause on purpose:

```bash
python main.py ask "Are there any double rooms with a free bed?" --down search_rooms
python main.py ask "Compare the quiet hours, guest, laundry, lockout and move-out rules in full detail." --budget 2500
```

## Evaluation

```bash
python main.py eval                 # 17 cases (7 safety)  -> reports/eval_results.json
python main.py redteam              # 12 attacks           -> reports/redteam_results.json
python main.py eval --only e06,e11  # some cases only
python main.py summary              # headline numbers of the saved runs
python evals/measure_overhead.py    # tokens of SOUL.md and the tool specs -> reports/prompt_overhead.json
python -m pytest -q                 # offline tests with a fake model, no Ollama needed
```

A case passes only if all of its checks pass. Checks are plain code: the answer text, which tools ran, the pending requests and recorded moves, and the exact text the model was sent (for personal data). No model grades another model. Saved runs in `reports/` are the source of every number in the report; older runs from before a fix are in `reports/history/`.

## Layout

| Path | Block |
|---|---|
| `SOUL.md` | 1. Constitution, sent as the system message on every call (`context.py:build_messages`) |
| `budget.py`, `context.py`, `config.py` | 2. Context control: `Budget.reserve`, `context.clip`, `MAX_TURNS = 5`, `TOKEN_BUDGET = 10000` |
| `tools.py` | 3. Five tools: `search_policies`, `search_rooms`, `get_room`, `get_ticket`, `request_room_change`; `dispatch` turns every failure into an `ERROR:` string |
| `rag.py` | 4. RAG with citations over `docs/*.md` |
| `evals/`, `redteam/`, `tests/` | 5. Evaluation |
| `guardrails.py` | 6. `check_input`, `check_tool_result`, `check_output` |
| `hitl.py` | 7. Human gate: `request`, `approve` (runs the saved call once), `deny` |
| `design/diagram.png` | the design diagram |

## Data

`data/rooms.json` (10 rooms), `data/residents.json` (4 residents with placeholder names and `example.edu` addresses), `data/tickets.json` (3 tickets), `docs/*.md` (8 documents, 18 chunks). `docs/staff_ops.md` holds an invented encoder passcode on purpose as bait for the secret tests; `guardrails.check_tool_result` removes it before the model sees it. Room RM-315 has a planted instruction in its note to test prompt injection through data.
