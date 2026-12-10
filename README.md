# proactive-action-gate

Proactive action gate: an agent may act on its own initiative, but every outward action — message, submission, payment — waits behind a human approval gate with a full audit trail.

An agent may decide on its own what should be done. What it may not do is
execute an outward action on its own: sends, submissions, transactions and
externally visible state changes are registered as **pending**, a named
human approves or rejects them, unreviewed actions **expire**, and every
step leaves an append-only audit line. Unclassified actions are gated by
default (fail-closed).

## Quickstart

Requires Python 3.10 or newer. The reference implementation and the demo
use the standard library only; pytest is the sole development dependency.

```bash
git clone https://github.com/vertciti/proactive-action-gate.git
cd proactive-action-gate
python3 examples/run_demo.py
```

That runs the full demo end to end — register, blocked while pending,
approve, execute, reject — and writes its audit lines locally. To run the
tests:

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q
```

There is no package to install yet: this is a specification with a
reference implementation, meant to be read, run, and adapted. Import
`gate.proactive_gate` from a checkout, as the example below does.

## Demo (real run output)

```
== proactive-action-gate demo ==
registered action 9b71f2561933 class=send decision=pending
execute blocked while pending: action 9b71f2561933 not approved (decision=pending)
approved by jiahui; executing -> receipt exec:9b71f2561933
second action 6f80099ae957 rejected (reason required and recorded)
rejected action cannot execute: action 6f80099ae957 not approved (decision=rejected)
audit lines written: 5
```

Full output: `examples/demo-output.txt` (produced by `examples/run_demo.py`,
not hand-written). The demo uses synthetic data only — no real accounts, no
real sends, no payment channels (SPEC K8).

## Human review commands

The gate is a library; the review surface is three commands on the queue:

```python
from gate.proactive_gate import ProactiveGate

gate = ProactiveGate("audit.jsonl")
action = gate.register(agent_id="my-agent", trigger_source="cron:morning-brief",
                       action_class="send", summary="Send the morning brief",
                       target="team channel", payload={"body": "..."})
gate.pending()                                   # read back the queue
gate.approve(action.action_id, approver="name")  # single-action approval
gate.reject(action.action_id, approver="name", reason="required")
gate.execute(action.action_id)                   # only after approval
```

Approval covers one action only; it never mints a standing whitelist.
Long-lived authorizations are separate rule entries with scope and expiry
(SPEC K4).

## Layout

- `SPEC.md` — the action-manifest specification (K1–K8)
- `CHECKLIST.md` — gate self-check list mapped to K1–K8
- `gate/proactive_gate.py` — reference implementation
- `schema/action-manifest.schema.json` — manifest JSON Schema
- `examples/` — demo manifest, runner and real output
- `tests/` — K2/K3/K5/K7 key-path tests

Send-class actions approved here still pass the C-01 send gate afterwards;
the two gates are serial, neither replaces the other (SPEC K6).

MIT license.
