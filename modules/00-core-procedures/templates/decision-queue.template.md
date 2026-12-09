# Decision Queue

Continuously numbered. The user clears items by number in a single reply
(e.g. "1: yes, 3: park", where park means set aside for later). Numbers are never reused.

Non-urgent decisions only — time-sensitive, security, money-deadline, and
key-person items interrupt through the normal proactive channel (the way the agent messages the user unprompted) instead.

For low-stakes items only, a default-if-no-reply (what happens if the user never answers) and a resurface date (when the item comes back up) are
printed. Silence is NEVER consent for a purchase, send, filing,
cancellation, or any irreversible action — those need a ticket (a written, user-approved record of one exact action; see
OPERATING_PROCEDURES.md).

Status key: open / decided / parked. When an item is decided or parked,
move it to Resolved below and keep its number.

<!-- ext:queue-header — extension anchor (registered in module
    00's extension-point registry). Module 08, when installed,
    adds its queue item-type definitions between this comment
    and the closing marker. -->
<!-- /ext:queue-header -->

## Open

<!-- Item format (pinned — numbered_register.py check reads it): each
    item starts at column 0 as its number, a period, and a space,
    under ## Open while open and under ## Resolved once decided or
    parked. Continuation lines are indented. Numbers come from
    `numbered_register.py add`, never from reading this file. Keep
    this comment. -->

<!-- Item shape (delete this comment once the first real item lands;
    numbering starts at 1 with the first real item):

N. **<Short title>** — <context in one or two lines>
  Decision: <the exact question>
  Default if no reply: <low-stakes default>, resurface <YYYY-MM-DD>.
  Smallest ask: "<the one-line reply that settles it>"
-->

## Resolved

<!-- Decided and parked items, newest first, each with its outcome
    and date, keeping the column-0 `N. ` format from ## Open:

N. **<Short title>** — <decided|parked> <YYYY-MM-DD>: <outcome>
-->
