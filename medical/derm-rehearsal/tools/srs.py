"""srs.py — the review scheduler and its state file. Pure: nothing
here knows any medicine, any pack, or any grader.

  new_card / schedule
           — a 3-outcome modified SM-2 over one card's state:
               pass     reps += 1; interval 1d -> 3d ->
                        round(interval * ease), capped at 180d;
                        ease = min(2.5, ease + 0.1)
               partial  interval = max(1, round(interval * 0.5));
                        ease = max(1.3, ease - 0.15); reps unchanged
                        (no growth)
               miss     reps = 0; interval 1d (an error in the
                        card's area is a miss before it gets here)
             The pass interval uses the ease the card had going in;
             the ease update applies from the next review. round()
             is half-up; ease is kept to two decimals.
  reconcile
           — import-reconcile and load-time derive: a derived card
             not in the state gets a new-card state; a card whose
             source hash changed goes back to box 0 (the new-card
             state, under the new hash). A card no longer derived
             (case retired or removed) stays dormant in the state,
             never queued.
  queue    — due-first, then new cards up to the day's new-card
             allowance, capped at the batch size.
  check_state_path / load_state / save_state
           — the state file (srs-state.json) is private learner
             data: never inside the content pack, never inside the
             kit repository (or the git work tree holding the
             module), never reported, and out of pack verification
             scope (verify_pack reads manifest.json and the files it
             names only). save_state writes atomically, mode 0600.
"""
import datetime
import json
import os
import tempfile

OUTCOMES = ("pass", "partial", "miss")
EASE_START, EASE_MAX, EASE_MIN = 2.5, 2.5, 1.3
EASE_UP, EASE_DOWN = 0.1, 0.15
FIRST_INTERVAL, SECOND_INTERVAL, MAX_INTERVAL = 1, 3, 180
NEW_PER_DAY = (4, 8)      # allowed range for new cards per day
BATCH = (5, 10)           # allowed range for cards per batch
DEFAULT_NEW_PER_DAY, DEFAULT_BATCH = 6, 8
STATE_VERSION = 1
STATE_NAME = "srs-state.json"
MODULE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class StateRefused(Exception):
    def __init__(self, code, detail):
        super().__init__(f"{code}: {detail}")
        self.code, self.detail = code, detail


# ------------------------------------------------------------ scheduler

def _round(x):
    """Half-up rounding (Python's round() is half-even)."""
    return int(x + 0.5)


def _iso(d):
    return d.isoformat()


def _date(s):
    return datetime.date.fromisoformat(s)


def new_card(source_hash):
    """Box 0: never reviewed (or reset by a changed source hash)."""
    return {"source_hash": source_hash, "reps": 0, "interval": 0,
            "ease": EASE_START, "due": None, "last": None}


def is_new(card):
    return card["due"] is None


def schedule(card, outcome, today):
    """Return the card's next state after one graded review on
    `today` (a datetime.date). Pure: the input is not modified."""
    if outcome not in OUTCOMES:
        raise ValueError(f"outcome must be one of {OUTCOMES}")
    reps, interval, ease = card["reps"], card["interval"], card["ease"]
    if outcome == "pass":
        reps += 1
        if reps == 1:
            interval = FIRST_INTERVAL
        elif reps == 2:
            interval = SECOND_INTERVAL
        else:
            interval = _round(interval * ease)
        interval = min(MAX_INTERVAL, interval)
        ease = min(EASE_MAX, round(ease + EASE_UP, 2))
    elif outcome == "partial":
        interval = min(MAX_INTERVAL, max(1, _round(interval * 0.5)))
        ease = max(EASE_MIN, round(ease - EASE_DOWN, 2))
    else:
        reps, interval = 0, FIRST_INTERVAL
        ease = max(EASE_MIN, round(ease - EASE_DOWN, 2))
    out = dict(card)
    out.update(reps=reps, interval=interval, ease=ease,
               due=_iso(today + datetime.timedelta(days=interval)),
               last=outcome)
    return out


# ---------------------------------------------------------------- state

def empty_state():
    return {"version": STATE_VERSION, "packs": {}}


def pack_state(state, pack_id):
    return state["packs"].setdefault(
        pack_id, {"cards": {}, "daily": {"date": None, "new": 0}})


def reconcile(state, pack_id, hashes):
    """hashes: {card_id: source_hash} for every card derived now.
    Mutates and returns the pack's state; reports what changed as
    {"added": [...], "reset": [...]}."""
    ps = pack_state(state, pack_id)
    added, reset = [], []
    for cid in sorted(hashes):
        h = hashes[cid]
        cur = ps["cards"].get(cid)
        if cur is None:
            ps["cards"][cid] = new_card(h)
            added.append(cid)
        elif cur["source_hash"] != h:
            ps["cards"][cid] = new_card(h)
            reset.append(cid)
    return {"added": added, "reset": reset}


def new_left(state, pack_id, today, new_per_day):
    daily = pack_state(state, pack_id)["daily"]
    used = daily["new"] if daily["date"] == _iso(today) else 0
    return max(0, new_per_day - used)


def count_new(state, pack_id, today):
    daily = pack_state(state, pack_id)["daily"]
    if daily["date"] != _iso(today):
        daily["date"], daily["new"] = _iso(today), 0
    daily["new"] += 1


def _check_limits(new_per_day, batch):
    lo, hi = NEW_PER_DAY
    if not (isinstance(new_per_day, int) and lo <= new_per_day <= hi):
        raise ValueError(f"new_per_day must be {lo}-{hi}")
    lo, hi = BATCH
    if not (isinstance(batch, int) and lo <= batch <= hi):
        raise ValueError(f"batch must be {lo}-{hi}")


def queue(state, pack_id, card_ids, today,
          new_per_day=DEFAULT_NEW_PER_DAY, batch=DEFAULT_BATCH):
    """The next batch: due cards first (earliest due, then deck
    order), then new cards in deck order (the order of `card_ids`) up
    to the day's remaining new-card allowance, at most `batch` in all.
    Only `card_ids` (the cards derived now) are eligible."""
    _check_limits(new_per_day, batch)
    cards = pack_state(state, pack_id)["cards"]
    live = [c for c in dict.fromkeys(card_ids) if c in cards]
    order = {c: i for i, c in enumerate(live)}
    due = sorted((c for c in live if not is_new(cards[c])
                  and _date(cards[c]["due"]) <= today),
                 key=lambda c: (cards[c]["due"], order[c]))
    new = [c for c in live if is_new(cards[c])]
    new = new[:new_left(state, pack_id, today, new_per_day)]
    return (due + new)[:batch]


# ------------------------------------------------------------ state I/O

def _inside(path, root):
    path, root = os.path.realpath(path), os.path.realpath(root)
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def _work_tree(start):
    d = os.path.realpath(start)
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def default_state_path():
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, "muse-derm-rehearsal", STATE_NAME)


def _install_root(module_dir):
    """The install tree above the module (medical/derm-rehearsal
    sits two levels below the kit root). Never / or $HOME: an
    install that shallow keeps the boundary at the module itself,
    so the learner's default state path is never refused."""
    root = os.path.dirname(os.path.dirname(module_dir))
    if root in (os.path.sep, os.path.realpath(os.path.expanduser("~"))):
        return module_dir
    return root


def check_state_path(path, pack_dir, module_dir=MODULE):
    """Q13 guardrails. Raises StateRefused when the state file would
    sit inside the content pack, the module, or the git work tree
    that holds the module (the kit repository). On a non-git install
    there is no work tree, so the boundary falls back to the install
    tree above the module — private learner data never sits inside
    the installed tree either way."""
    if not path:
        raise StateRefused("SRS_STATE_PATH", "no state path")
    if pack_dir and _inside(path, pack_dir):
        raise StateRefused("SRS_STATE_IN_PACK",
                           "the review state is private learner data "
                           "and never lives inside the content pack")
    mod = os.path.realpath(module_dir)
    repo = _work_tree(module_dir) or _install_root(mod)
    if _inside(path, module_dir) or _inside(path, repo):
        raise StateRefused("SRS_STATE_IN_REPO",
                           "the review state is private learner data "
                           "and never lives inside the kit repository")
    return os.path.abspath(path)


def load_state(path):
    if not os.path.exists(path):
        return empty_state()
    with open(path, encoding="utf-8") as fh:
        state = json.load(fh)
    if not isinstance(state, dict) or \
            state.get("version") != STATE_VERSION or \
            not isinstance(state.get("packs"), dict):
        raise StateRefused("SRS_STATE_UNREADABLE",
                           f"{os.path.basename(path)} is not a version "
                           f"{STATE_VERSION} review state")
    return state


def save_state(path, state):
    """Atomic write (temp file + rename), owner-only permissions."""
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".srs-", dir=d)
    try:
        os.chmod(tmp, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(state, fh, indent=1, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
