# Sturdy and the trainer chat

Sturdy also runs as a private page inside Claude. There it keeps the training log in the page's own database, so the chat can read what was done and send coaching back. The code is the same as the GitHub Pages app; `sync.js` only wakes up inside Claude. No log data belongs in this repository, because it is public.

## Read before coaching

List the `log` collection of the page's database.

- `log/now`: `rungNames` (where each ladder is, in words), `levels` (rung indexes from 0), `tests` (benchmarks), `kit`, `kneeGate` (settled mornings so far), `kneeMode`, `plan` (the trainer's plan in use, or null), `coachAck` (the answer to the last message), `savedAt`.
- `log/YYYY-MM`: `history` (one entry per session: `d`, `id`, `title`, `mins`, `sets` done `of` planned, `early`, `rungs` used, `rate` easy/right/hard), `pain` (0–10 per area; a missing area was not rated), `checks` (next-morning knee checks: `ok`, `sore` or `worse`).

Entries from before January 2027 have only the date, session and minutes. Say how old the newest entry is. A gap means nothing was logged, which is not the same as nothing done.

## Send coaching back

Write one document, `coach/now`. It replaces the previous message. Read it first for its version.

    {"id": "2027-01-04-a", "d": "2027-01-04", "note": "Plain text, up to 1500 characters.",
     "levels": {"shoulder": 3},
     "plan": {"why": "…", "week": ["cmend1","rest","cmend1","rest","cmend1","yoga","rest"],
              "sessions": {"cmend1": {"title": "…", "short": "Mend", "desc": "…", "focus": ["Back"], "rehab": true,
                "blocks": [{"h": "Warm-up"}, {"drill": "catcow"}, {"slot": "shoulder", "rest": 20},
                           {"drill": "wallsit", "sets": 3, "secs": 40, "rest": 30},
                           {"move": {"n": "…", "d": "…", "mode": "reps", "reps": "8 / side", "sets": 2}}]}}}}

- `id` must be new each time. `levels` and `plan` are optional. `plan: null` brings back the built-in week.
- `week` is Monday first. It takes built-in session ids (`SESSIONS` in `index.html`) or ids defined in `sessions`, which start with `c`.
- `slot` is a ladder, `drill` a fixed exercise, `move` a new exercise (no animation). `sets`, `rest`, `secs` and `reps` override the dose.
- Text must not contain `<` or `>`.

James sees a card on Today with the note and the list of changes. Nothing changes until **Use this** is tapped. `log/now.coachAck` then reads `used`, `skipped` or `read`; `problem` with a `why` means the message broke a rule above and James was not shown it.

## Publish

`python3 dev/build_artifact.py OUTDIR`, then publish the files over the existing page. Declare `db` with owner-only rules. Publishing reloads the page for anyone who has it open, so don't do it while a workout may be running. Test with `python3 dev/synctest.py OUTDIR`.
