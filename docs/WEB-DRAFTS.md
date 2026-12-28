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
