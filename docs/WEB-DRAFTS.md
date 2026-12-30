# Check chat commands across slow frames

A shortcut can open a window before the chat field receives focus. The slash
may still be visible even though the intended command never reached chat.
Use this offline check for commands whose expected response leaves the HUD
clear. Keep commands that intentionally open panels or act on items in a
separate test.

```sh
python3 swg-tests.py web-fleet drafts observed.json --plan planned.json \
  --expected-sha "$WASM_SHA256" --expected-run "$RUN_NONCE"
```

A trusted adapter must observe the selected game client and read back the
visible draft. Keep the plan separate and freeze it before input. Pin a fresh
run ID (32 lowercase hex digits) and the full WASM SHA-256 independently.
Use anonymous ordinals alone. Keep both files private, since short commands
can be guessed from their digests.

## Record the plan and observations

Both files are UTF-8 JSON objects with `schema`, `run`, `sha256` and one
additional field. Each may be up to 8 MiB.

* **Plan** uses schema `swg-draft-plan-v1` and a `cases` array. Each entry
  has `case`, `actor`, `surface`, `controller` and `draft_sha256`. Use
  1–4,096 unique case IDs between 1 and 2,147,483,647. Use 1–128 for the
  other IDs. Assign each actor one surface and each surface one controller.
  Record the digest of the intended nonempty command including its slash.
* **Observations** use schema `swg-drafts-v1` and a `traces` array. Each
  entry has `case` and `frames`. Include every planned case exactly once,
  even if its frames end early or the array is empty. Give retries new IDs
  and preserve earlier outcomes.

Each frame has exactly these fields.

| Fields | What to capture |
| --- | --- |
| `phase` | One of the five stages below, in order. |
| `ms`, `frame` | Positive milliseconds on a common monotonic clock and the selected client's advancing frame counter. |
| `selected`, `surface`, `controller` | Actual selected actor, input surface and owner. Zero signals lost or unknown ownership. |
| `chat` | Boolean indicating the in-game chat editor has keyboard focus. |
| `draft_sha256` | Lowercase SHA-256 of the visible draft's exact UTF-8 bytes. Preserve case and spaces. Hash the empty string only if visibly empty. Use null if unreadable. |
| `submits`, `effects` | Cumulative submission and matching response counts since the attempt began. An expected rejection can be a valid response. |
| `panel_changes`, `item_actions` | Cumulative unexpected panel changes and item actions, including transient shortcuts between samples. Both must stay zero. |

| Phase | Chat focus | Visible draft | Submits | Matching responses |
| --- | --- | --- | --- | --- |
| before | false | empty | 0 | 0 |
| ready | true | empty | 0 | 0 |
| typed | true | exact planned command | 0 | 0 |
| effect | false | empty | 1 | 1 |
| clear | false | empty | 1 | 1 |

Require a new draw for each observation. Consecutive samples within one
attempt must advance by at most 6,000 ms and 1,000,000 frames. Keep the
surface exclusive through the last observation. Never reuse actor frames.

## Use the report

Exit zero requires all traces confirmed. A nonzero exit with `holds` gives
the first observed reason per affected case. A malformed or inconsistent
recording returns an error without partial credit. A confirmed trace supports
input delivery only. Check gameplay assertions and cleanup separately with
[activity evidence](WEB-FLEET-OPERATIONS.md).

The reviewer sends no input and cannot authenticate the adapter. The live
operator must stop before submission if focus, draft or side effects are
uncertain. If a submission might have reached the client, inspect the
existing result before considering another action.

## Check a roster or highlight while it settles

A roster can still be painting when its character becomes available. A
highlight can lag behind a pointer move. Review these transitions separately
from chat. Use the passive [settling helper](../swg_test_studio/web_fleet/settle.mjs)
with observations from a trusted adapter.

```js
import { settleWindow } from "./swg_test_studio/web_fleet/settle.mjs";

const window = settleWindow(plan, anchor);
let decision;
for (const sample of recordedSamples) {
  decision = window.observe(sample);
  if (decision.status !== "pending") break;
}
if (!decision || decision.status === "pending") decision = window.finish();
```

* Freeze one plan per check. Include the pinned `run`, `sha256`, `case`,
  `actor`, `surface` and `controller` above, the `target` (`roster` or
  `highlight`), and the expected cumulative `inputs` and `submits` for the
  attempt. Each submission counts as an input. Allow at most one submission.
* Record a fresh anchor at `step` 0 and every subsequent observation at
  consecutive steps. Each record repeats the plan fields, replacing
  `actor` with the independently verified `selected` actor. Include `acks`
  for the number of acknowledged inputs. All counts must match the plan
  throughout the window, with one acknowledgement per issued input.
* Include monotonic integer `ms`, the selected client's positive engine
  `count` and renderer `draws`. All must advance. Set `clean` to true only
  with continuous ownership, the same selected control and actor, balanced
  input events and no unexpected UI changes, including between captures.
  The login probe's frame count alone cannot establish these conditions.
* Set `view` to `match` for the exact expected state. Use `settling` only for
  a recognized transition on that same target. Unknown identity, a changed
  selection or a lost control must stop the check.

Use a maximum of eight observations within 3,000 ms of the anchor. The
adapter enforces its own capture deadline and calls `finish()` on interruption.
Two consecutive matches after the anchor yield `settled`. Any hold ends
that attempt. Invalid plans or anchors throw. Keep the full trace, including
any earlier failure. The helper never retries a click or submission and gives
no permission for further input. Verify game results separately.

## Review the tutorial checkbox under the game cursor

During character creation the pointer can hide part of the check mark.
The empty surname field can also show a blinking caret. To review one
recorded attempt, use the passive [checkbox helper](../swg_test_studio/web_fleet/tutorial.mjs)
with the same pinned highlight plan, zero submissions and the input count
immediately before aiming.

```js
import { reviewTutorialToggle } from "./swg_test_studio/web_fleet/tutorial.mjs";

const decision = reviewTutorialToggle(plan, records);
```

Record three consecutive windows on the same form, each with one
`settling` anchor and exactly two new `match` samples. Keep the nine
records in order. Restart `step` at zero for each anchor. Continue the
clock and counters across windows with at most 3,000 ms between them.
The anchor adds `action`. The two samples add `cursor`, `mark`, `source`
and `surname` to the [highlight fields](#check-a-roster-or-highlight-while-it-settles).

| Anchor action | Extra acknowledged inputs since inspection | Cursor | Mark | Source |
| --- | ---: | --- | --- | --- |
| `inspect` | 0 | `away` | `checked` | `null` |
| `aim` | 1 | `over` | `exposed` | Final inspection frame count |
| `toggle-park` | 3 | `away` | `clear` | Same inspection frame count |

The adapter verifies a single aim, one balanced click and one move away.
Count a complete click once. Keep the original checked frame privately.
Require the same panel, unchanged given name and either a `blank` surname
or the exact calibrated `caret`. Hold on partial strokes or any extra ink.
Use `exposed` only when the pointer matches the target and the visible
parts of the tick match that original frame. Verify the whole glyph again
after parking. A covered glyph alone cannot establish its initial state.

A hold ends the attempt. Preserve the failed phase without replaying any
input. A settled review only describes the checkbox. Verify character
creation and entry into the world independently.

## Read a slow draft before pressing Enter

In one run, five of nine attempts stopped at the slash and one at the
full draft. The original rejected frames were missing. In the next run,
two clients showed a slash with a bright caret. All six saved frames
missed multiple visual checks, even after the display settled. Preserve
every rejected frame privately. Recheck a slow display without retyping.
If a repeatable mismatch remains, compare the saved frames with a
reviewed reference before changing the recognition rules.

Use `settleWindow` with `target: "draft"` before submitting. Keep one
input owner on the surface throughout the attempt. Freeze the exact
lowercase SHA-256 digests of the previous text (`prior`) and the new
nonempty text (`expected`) before typing. For a slash check the two
strings are empty and `/`. For the complete command they are `/` and
the entire intended line, including the slash. Check each transition
separately. Never use the observed result to construct the plan.

* At step zero bind the last verified prior text to the time and
  advancing counters at acknowledgement of the planned keystrokes.
  Use a positive cumulative `inputs` count and zero `submits`.
* Replace `view` with `chat: true` and `draft_sha256` on every record.
  Read up to four fresh observations within 5,500 ms of the anchor.
  Keep the owner, chat focus, input and acknowledgement counts fixed.
  Stop on any side effect, unreadable text or other unexpected content.
* The previous text may remain visible until the first exact match.
  After that, the next observation must match too. Returning to the
  previous text ends the check. A hold is final for that attempt.

A settled pair supports visual review only. Verify the exact final text,
ownership and focus again before any separately authorized submission.
The helper issues no input and cannot establish that a command ran.

## Distinguish a delayed reply from a redraw

In a run of 18 commands, every capture passed a 40-pixel change check.
Thirteen of those captures still lacked the response. The footer alone
changed more than 500 pixels. First replies appeared 240 to 760 ms after
submission. Fifteen had two consecutive matching frames. The other three
were visible again during cleanup. Keep those later observations separate
from the original decisions.

With a trusted adapter that can distinguish new lines, use the same window
with `target: "reply"` and exactly one acknowledged submission.

1. Pin `expected` in the plan to the lowercase SHA-256 digest of the exact
   expected reply encoded as UTF-8. Use a fixture string appropriate to
   the build and locale. Keep raw messages out of shared traces.
2. Preserve an independent line counter across the submission. At step
   zero use the last pre-submit `sequence` and `line: null` in place of
   `view`. Bind the anchor to the submission time and acknowledged input.
   Do not skip a fast reply by sampling the baseline after sending.
3. While the same view is clear and no new line has appeared, repeat that
   sequence with a null line. Ignore cursor changes, scrolling decorations
   and changes in the footer. When the next line arrives, increment the
   sequence once and supply its exact digest in `line`. Keep both values
   unchanged while that same line remains visible. Preserve the engine,
   render, time and actor checks above.

Two advancing observations of that single new reply can settle the window.
A stale line, a different message, a second reply or loss of the first
match ends the attempt. If the adapter cannot distinguish an old line
from a new one, hold the case. A digest verifies equality only. It cannot
establish who sent a message or when it arrived.
