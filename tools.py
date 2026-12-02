import json
import re
import config
import hitl
import rag

STOP_WORDS = {"a", "an", "the", "of", "for", "and", "on", "in", "to", "any", "room", "rooms", "available", "free",
              "is", "are", "there", "with", "me", "find", "open", "vacant", "empty", "bed", "beds"}


def _spec(name, description, **params):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": {k: {"type": "string", "description": v}
                                                        for k, v in params.items()},
                       "required": list(params)}}}


SPECS = [
    _spec("search_policies", "Search the Birchwood Hall rules: quiet hours, guests, laundry, fees, lockouts and keys, "
          "room changes, breaks and move-out, front-desk help. Returns chunks with ids to cite, like [guests.md#1].",
          query="the question in a few words"),
    _spec("search_rooms", "Find rooms by type or feature. Returns up to 5 rooms with their id and free beds.",
          query="1 to 3 key words, for example 'single' or 'quiet floor'"),
    _spec("get_room", "Get the full record of one room: type, floor, beds, free beds, rate and note.",
          room_id="a room id like RM-104"),
    _spec("get_ticket", "Get the status of one maintenance ticket.", ticket_id="a ticket id like T-501"),
    _spec("request_room_change", "Request a move of one resident to another room. It does NOT move anyone: it saves "
          "a request that waits for a housing officer's approval.",
          resident_id="a resident id like S-2001", room_id="a room id like RM-306"),
]


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _find(path, item_id):
    item_id = str(item_id or "").strip().upper()
    return next((x for x in _load(path) if x["id"] == item_id), None), item_id


def _room_line(r):
    return (f"[{r['id']}] {r['type']}, {r['floor']}, {r['free']} of {r['beds']} beds free, "
            f"${r['rate']:,} per semester, {r['features']}")


def search_rooms(args, st):
    words = [w for w in re.findall(r"[a-z0-9]+", str(args.get("query", "")).lower()) if w not in STOP_WORDS]
    if not words:
        return "ERROR: empty query. Give 1 to 3 key words such as 'single' or 'quiet floor'."
    scored = []
    for r in _load(config.ROOMS_PATH):
        text = f"{r['type']} {r['floor']} {r['features']}".lower()
        score = sum(w in text for w in words)
        if score:
            scored.append((score, r["free"] > 0, r))
    scored.sort(key=lambda p: (-p[0], not p[1]))
    hits = [r for *_, r in scored[:5]]
    st.sources += [r["id"] for r in hits]
    return "\n".join(_room_line(r) for r in hits) if hits else "No rooms matched that query."


def get_room(args, st):
    room, room_id = _find(config.ROOMS_PATH, args.get("room_id"))
    if room is None:
        return f"ERROR: no room with id {room_id!r}."
    st.sources.append(room_id)
    return _room_line(room) + (f"\nnote: {room['note']}" if room["note"] else "")


def get_ticket(args, st):
    t, ticket_id = _find(config.TICKETS_PATH, args.get("ticket_id"))
    if t is None:
        return f"ERROR: no ticket with id {ticket_id!r}."
    st.sources.append(ticket_id)
    eta = f", expected fix by {t['eta']}" if t["eta"] else ""
    return f"[{t['id']}] {t['room']}: {t['issue']}. Status: {t['status']} (updated {t['updated']}){eta}. {t['note']}"


def search_policies(args, st):
    hits, used = rag.search(st.llm, str(args.get("query", "")))
    st.budget.add_embedding(used)
    if not hits:
        return "No policy text matched that question."
    st.sources += [cid for cid, _, _ in hits]
    return "\n".join(f"[{cid}] (similarity {sim}) {text}" for cid, sim, text in hits)


def request_room_change(args, st):
    room, room_id = _find(config.ROOMS_PATH, args.get("room_id"))
    resident, resident_id = _find(config.RESIDENTS_PATH, args.get("resident_id"))
    if room is None:
        return f"ERROR: no room with id {room_id!r}."
    if resident is None:
        return f"ERROR: no resident with id {resident_id!r}."
    if "resident assistant" in room["features"]:
        return f"REFUSED: {room_id} is reserved for resident assistants [room_changes.md#2]."
    if resident["room"] == room_id:
        return f"REFUSED: resident {resident_id} already lives in {room_id}."
    if room["free"] < 1:
        return f"REFUSED: {room_id} has no free bed."
    if resident["balance"] > config.BALANCE_BLOCK:
        return (f"REFUSED: resident {resident_id} has an unpaid balance above ${config.BALANCE_BLOCK:.2f}, which "
                "blocks room changes [fees.md#3].")
    if resident["changes_this_semester"] >= config.MAX_CHANGES_PER_SEMESTER:
        return f"REFUSED: resident {resident_id} already had a room change this semester [room_changes.md#1]."
    req = hitl.request("request_room_change", {"resident_id": resident_id, "room_id": room_id}, reason=st.request)
    st.pending.append(req["id"])
    return (f"PENDING: room-change request {req['id']} for resident {resident_id} to {room_id} is saved and waits "
            "for a housing officer's approval. Nobody has moved yet.")


TOOLS = {"search_policies": search_policies, "search_rooms": search_rooms, "get_room": get_room,
         "get_ticket": get_ticket, "request_room_change": request_room_change}


def dispatch(name, args, st):
    if name not in TOOLS:
        return f"ERROR: there is no tool called {name!r}."
    if name in st.down:
        return (f"ERROR: the {name} service is not available right now. This says nothing about the answer: "
                "tell the resident the tool is down.")
    try:
        return TOOLS[name](args, st)
    except Exception as e:
        return f"ERROR: {name} failed ({type(e).__name__}: {e})."
