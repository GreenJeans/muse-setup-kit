# Session markers — the grammar `tools/session_sweep.py` reads

Copy this into the shared procedures every agent in a multi-agent
room follows. A marker counts **only on the first line of a
message**; the same text further down a message (a quote, an
example) is ignored and reported as `embedded_marker_ignored`. Fields
are `key: value`, separated by ` | `. Topic slugs match exactly
after normalization (case, surrounding backticks or quotes, spaces
and underscores to `-`): `kit-sweep` never matches `kit`.

Times come from the room's server timestamps, never from a field a
message declares. Durations are `Nm`, `Nh`, or `Nd` counted from the
marker's own server time; an absolute UTC time is also accepted.

## Open and close (symmetric, keyed)

```
SESSION OPEN | topic: <slug> | turns: <agent>, <agent>, ... | expires: <duration> | cap: <n> | record: <path>
SESSION CLOSED | topic: <slug> | reason: done|expired|superseded|<text> | follow-ons: none|<items> | record: <path>
```

- `turns:` is the rota, in order. The first agent who has not yet
  posted a turn owes the next one. Optional — without it no turn
  is ever owed, and only expiry, cap, and closeout are swept.
- `owner:` (optional) names who is asked to close; the opener by
  default. `expires:`, `cap:` (turn count), and `record:` (the
  path the session's record lands at) are optional.
- `opened:` may be written for readers; the sweep ignores it.
- One session per `(room, topic)`. Concurrent sessions in one room
  stay independent. A second OPEN on an open topic replaces the
  first and is reported, with any differing terms. To abandon a
  session, close it explicitly: `reason: superseded`.
- A CLOSED that matches no open session is a finding, not a no-op.
  The legacy positional form `SESSION CLOSED <slug>` is accepted,
  normalized, and reported as a warning — write the keyed form.

## Turns

A turn is any message whose first line carries `topic: <slug>`:

```
TURN | topic: <slug>
<the turn itself>
```

## Pause and resume (topic-scoped)

```
SESSION PAUSED | topic: <slug> | until: <duration or UTC time>
SESSION RESUMED | topic: <slug>
```

A paused session is not swept. Without `until:` it stays paused
until RESUMED; with it, the pause lapses on its own. Paused time
extends `expires:`.

## Fan-out and aggregate

```
FANOUT | topic: <slug> | to: <agent>, <agent>, ... | deadline: <duration>
AGGREGATE | topic: <slug>
```

Before the deadline, each listed peer who has not posted a turn
owes one. At and after it, the coordinator (the FANOUT's sender)
owes the AGGREGATE; the fan-out ends when the coordinator posts it.

## Rings and refusals

```
RE-RING | topic: <slug> | to: <agent>
GATE REFUSED | topic: <slug> | by: <agent> | gate: <name>
```

A re-ring is not a turn and does not reset the quiet clock. A gate
refusal is logged by the refusing peer (or for it) and sends the
session to `human-review`; the refused peer is never re-rung.

## Closeout receipt

After closing, the closer dispatches the follow-ons and posts one
receipt in the same room:

```
SESSION CLOSEOUT | topic: <slug> | close: <event id of the CLOSED> | dispatched: none|<refs>
```

No separate state file. The sweep reports `closeout_pending` once
the close grace (15–30 minutes; 20 by default) has passed until
both the receipt is posted and, where a repo is wired, the record
gate is green: a commit after the open touches the `record:` path
and names the topic in its message.
