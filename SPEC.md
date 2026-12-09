# SPEC — Proactive Action Manifest

## 1. Purpose and scope (K1)

This gate covers actions an agent initiates on its own: cron / scheduled
tasks, event triggers, and agent self-initiated reasoning. Actions a user
directly instructs in the current turn go through the existing permission
faces and are not re-reviewed here.

## 2. Action manifest

Fields (JSON Schema: `schema/action-manifest.schema.json`):

| Field | Meaning |
|---|---|
| `agent_id` | Acting agent / task identity |
| `trigger_source` | `{kind: cron \| event \| self_initiated, name, pointer}` |
| `action_class` | One of the classes in §3 |
| `summary` | Human-readable one line |
| `target` | Recipient, system or platform the action lands on |
| `payload` | Action body; hashed into the audit line |
| `ttl_seconds` | Pending lifetime; default 86400 (24h) |
| `rule_id` | Standing-rule entry, when a long-lived authorization applies |

## 3. Action classification (K2)

Gated classes (human approval required): `send`, `submit`, `transaction`,
`state_change`.

Whitelist classes (default allow): `read_only`, `internal` — read-only
queries, internal drafts, local file I/O, internal register entries.

Any action whose class is missing or not in this table is treated as gated.
Changes to this table are versioned audit events, never silent edits.

## 4. State machine

```
triggered -> pending -> approved -> executed
                    \-> rejected
                    \-> expired   (TTL passes while pending)
```

- Default is refusal (K3): pending, rejected and expired actions never
  execute. Silence is never consent.
- Review commands (K4): `approve` (single action only), `reject` (reason
  required), expiry is automatic. Long-lived authorizations are separate
  rule entries carrying scope and expiry, referenced by `rule_id`.
- The pending queue and decision history are readable back at any time (K7).

## 5. Audit trail (K5)

Every registration, approval, rejection, expiry and execution appends one
immutable audit line with fields: audit_id / timestamp / agent and task id /
trigger source / action class / summary / target / content hash (SHA-256 of
the canonical payload) / decision / approver / approval time / reason
(required on reject) / execution receipt / rule_id. Lines are JSONL,
append-only, and any line's content hash can be recomputed from the payload.

## 6. Relation to the C-01 send gate (K6)

A send-class action approved here must still pass the C-01 send gate before
it is sent. This gate holds no sending rights and replaces no specialist
approval face (payments included: the transaction class here is an
additional layer, never an exemption).

## 7. Reference implementation boundary (K8)

The reference implementation demonstrates the gate against a simulated
proactive task (a cron morning-brief send). It connects to no real account,
sends nothing externally, and touches no payment channel.

## 8. K1–K8 mapping

| Clause | Where satisfied |
|---|---|
| K1 trigger scope | §1; `trigger_source` is a required manifest field |
| K2 classification | §3; `gate/proactive_gate.py` class tables |
| K3 default refusal | §4; `execute()` raises unless `approved` |
| K4 review commands | §4; `approve` / `reject` (reason required) |
| K5 audit trail | §5; append-only JSONL with content hash |
| K6 C-01 serial gate | §6 |
| K7 readable queue + expiry | §4; `pending()`, TTL sweep |
| K8 implementation boundary | §7 |
