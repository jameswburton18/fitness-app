# Sturdy

A personal home strength & rehab app. One HTML file, no build step, no accounts, no equipment. On GitHub Pages all data stays on your phone in `localStorage`. The copy that runs inside Claude also keeps the log in that page's private database, so the trainer chat can read it ([dev/TRAINER.md](dev/TRAINER.md)).

## The program

Version 3 (Oct 2026) rebuilds the knee work around the right patellar tendon (previously told it's damaged; it flares after single-leg squats but tolerates wall sits). It follows the patellar tendinopathy evidence: progressive loading (heavy slow resistance over eccentric-only), guided by a pain-monitoring model where up to 3/10 is fine if it's back to normal by the next morning. The big-toe (1st MTP) push-off ladder and the rest of the week are unchanged from version 2.

| Day | Session | Focus |
|-----|---------|-------|
| Mon | Rehab A: Knee & Hip | Wall sits, knee ladder, side-of-hip ladder, calf + big-toe ladders |
| Tue | Upper Body + Core | Push & pull ladders, McGill Big 3, wall-sit and toe top-up |
| Wed | Rehab B: Hinge & Knee | Hinge + hamstring ladders, knee, side-of-hip, calf + big toe |
| Thu | Yoga Flow | Knee-friendly versions (figure-4 instead of pigeon) |
| Fri | Rehab C: Knee & Toe | Wall sits, knee, glute, side-of-hip, big toe, calf, balance |
| Sat | Conditioning + Upper | 3 low-impact rounds using the push/pull rungs, or a long walk |
| Sun | Rest | — |

- **Knee ladder** has four stages for the tendon:
  1. Holds: split squat hold → Spanish squat hold (stand-in without the band: 90° wall sit).
  2. Slow two-leg reps (3s down, 3s up): high box squat → chair box squat → split squat → decline squat (slant board or heels on books) → Spanish squat (stand-in: loaded decline squat).
  3. Heavier and single-leg: step-down → single-leg decline squat, two-leg up → single-leg decline squat → RFESS → loaded single-leg decline squat → skater squat.
  4. Springy work: pogo hops, skipping and strides in the toe ladder, which won't level past rung 4 until the knee reaches the single-leg decline squat.
- **Next-morning knee check.** The knee ladder doesn't move on the post-session rating alone. The morning after a knee session, Today asks how the knee is compared with before it. Moving up needs "Easy" plus 2 settled mornings in a row (3 in stage 1). Still sore or worse drops a rung; worse also offers knee mode. A check missed for 3+ days lapses.
- **Big-toe push-off ladder** builds loaded toe extension: seated toe-bend raise → towel-roll heel raises → supported toe-tuck rocks → pogo → skipping → strides.
- **Outer-foot block** (Dec 2026) on all three rehab days, for the ache on the outside of the foot after long walks (likely the peroneal tendons): banded eversion 3 × 15 slow, calf raises with a ball between the heels 3 × 12, and an outer-foot balance ladder (eyes open → eyes closed → eyes closed on a cushion, 3 × 30s / side). Same ≤3/10 rule.
- **Back, Hips & Shoulder** (Dec 2026): a ~25-minute stand-in, opened from *Something else instead*, for while the outer foot is being checked and the right shoulder settles. No calf raises, balance or hops, and no kit. It uses the **shoulder control ladder**: press-out holds → side-lying rotation → wall push-up plus → counter push-up → wall slide with lift-off → high rotation → overhead press → overhead swings. The first time, the shoulder part is a **test**: 5 reps of each step (counter push-up left out for the foot), then the finish sheet asks for the hardest comfortable one and saves it as your rung. It is not part of the weekly plan and doesn't count as a rehab day.
- **My kit** (loop bands, heavy band + door anchor, slant board, ankle weights, kettlebell) switches on exercises that need them. Rungs that need kit you haven't ticked use a kit-free stand-in.
- **Benchmarks** every 2 weeks: single-leg calf raises to fatigue (with metronome), toe-tuck kneel pain, step-down pain and knee drift, haunches pain. Every field starts empty or "not measured", with last time as a hint; only what you fill in or move is saved, and a second save the same day adds to that day's entry.
- A pain traffic light (≤3/10 and settled by morning = fine; 4–5 = stay or drop a rung; 6+/sharp = stop today) governs everything. After each session the app asks how each ladder felt and levels you up or down. Tapping Easy or Hard shows the rung you'll get next time.
- **Body check-in** (toe, knees, back, hamstring, outer foot, shoulder) is optional, folded under the finish sheet's ratings and on Progress. Sliders start as "not rated" and only the areas you move or tap are saved, so an untouched slider never copies the last score into today. Trends skip days without a score.
- **Knee level-ups** open a short celebration: the new move's demo, its dose, and a stage track showing the new rung (haptic, a chime if sound is on, confetti unless reduced motion is set). Dropping a rung stays a calm note.
- **Road back to football** (Today, and in full on Plan): the step-1 checkpoints from the plan, live from your latest benchmarks and knee ladder: 25 single-leg calf raises each side, toe kneel ≤2/10, step-downs ≤2/10, knee ladder at the single-leg decline squat. It shows "X of 4 checkpoints met", each with its number, or "not measured yet".

- **Sheets and undo** (Dec 2026): sheets slide up from the bottom and can be dragged down by the handle. Closing the finish sheet any way (button, backdrop, drag, Back) saves it, so tomorrow's knee check is never skipped. Rung changes and "Mark rest day taken" show an Undo toast. Android Back closes the open sheet, and in a session it asks before ending instead of leaving the app. Esc does the same on a keyboard.

- **Knee mode** for flare-ups (e.g. patellar-tendon pain just below the kneecap). Turn it on from Today (it's offered when the knee is logged at 3+/10) or the Library. It swaps the knee rung and squat-type drills for shallow isometric wall sits (5 × 45s), swaps quick step-ups for marching, pauses knee levelling, and adds a morning half-squat check. Three knee scores of ≤2 in a row end it automatically and restart the knee ladder one rung below where it was.

Existing data migrates automatically. Moving to v3 restarts the knee ladder at stage 1 and caps the toe ladder below pogo hops until the knee is ready.

## Looking ahead

- Today leads with the session; this week's count, rehab days and week streak sit on the *This week* card.
- **Something else instead** opens that session in the Today card with its contents first; *Start this instead* starts it, so one mis-tap can't start a session.
- Today shows a **Tomorrow** line under the session. Tap it, or any day in the *This week* strip, to see that day's session with its contents open. *Back to today* (or tapping the day again) returns; *Do it today* starts it now.
- On the Plan tab, each day expands to show what's in it.
- Previews use your current rungs and kit, and knee mode if it's on.

## The workout player

- Every exercise has a looping animated demo that follows the move's tempo (e.g. "3s down") and mirrors for left/right sets. The demos are drawn by a small 3D pictogram engine (`figure.js`), with the poses in `moves.js`.
- Controls: back · one big contextual button (Done / Start now / Pause / Skip rest) · next. Tap the timer to pause.
- Timed holds get a 5-second "get ready" count unless they follow a rest. Rests preview the next exercise and have a +15s button.
- Sound button (top right) cycles voice + beeps → beeps only → muted.
- **Tempo pacer:** rep exercises with a tempo in their description ("3s down, 3s up") get a *Pace it* pill on the demo. It shows down/up, a filling bar and the rep count, beeps on each phase if sound is on, and stops at the target. It never moves the session on; *Done* stays your tap.
- ✕ opens an end sheet: keep going, finish and log it, or discard.
- The Library and the "What's in it" list open a demo sheet for any exercise.

## Install on a phone (Pixel / Android)

1. Host the repo as a static site — GitHub Pages works out of the box:
   *Repo Settings → Pages → Source: **GitHub Actions*** (the included `pages.yml` workflow deploys on push).
2. Open the site in Chrome on the phone.
3. Tap **⋮ → Add to Home screen → Install**.

It then runs full-screen and offline like a native app.

## Files

- `index.html` — the app (UI, program data, workout player, progress tracking)
- `figure.js` — exercise-demo engine (tiny 3D rig with IK, rendered to SVG)
- `moves.js` — the animation for each exercise, keyed by exercise name
- `sync.js` — trainer-chat link: sends the log out and brings coaching in. Does nothing outside Claude
- `dev/` — authoring guide, contact-sheet renderer (`shoot.py`) and an end-to-end smoke test (`apptest.py`)
- `sw.js` — service worker for offline use
- `manifest.webmanifest`, `icon.svg` — PWA install metadata
- `.github/workflows/pages.yml` — GitHub Pages deploy

## Stepwise (`mum/`)

A second app for Mum's knees, built on the same engine. It lives at `/mum/` on the same GitHub Pages site and installs as its own app.

- **Her knees:** both since Aug 2026. Left: mild early osteoarthritis on X-ray (small bony spur), started after a slide at tennis. Right: a knock on furniture. Pain mainly going downstairs, in low squats and after long sitting. No kneeling.
- **Week:** three ~30-minute strength days (Mon, Wed, Fri), two walk + stretch days, a stretch + balance day, a rest day.
- **Ladders:** knee (wall sit → slow box squats → split squat → step-downs, loaded), side of hip, glute bridge, hinge, calf, and Back to running (march → pogo hops → skipping → walk-jog), which waits until the knee reaches the loaded step-down.
- Keeps Sturdy's next-morning knee check, knee mode, pain traffic light, check-ins and fortnightly benchmarks (stairs, step-downs, 30s sit to stand, calf raises).
- Shares `figure.js` and `moves.js` with Sturdy; a few new exercise names reuse existing animations (aliases at the top of `mum/index.html`).
- Data is stored under `stepwise.*` in `localStorage` and each app's service worker only clears its own caches, so both can sit on one phone.
- Smoke test: `python3 dev/mumtest.py OUTDIR`.

## Visual eval

`python3 dev/visualeval.py --out /tmp/eval` screenshots the key screens of the live branch and your working tree at phone size, runs 18 checks from the delightful-ui skill (does closing a sheet keep your input, can you undo, does Back stay in the app, tap targets, labels split mid-word, motion, reduced motion, layout shift, script errors), and writes a before/after page to `/tmp/eval/index.html`. Use `--base` and `--head` to compare any two git refs. Needs Python Playwright at the same version as the installed browser.
