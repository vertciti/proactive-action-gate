"""Proactive action gate (C-07 reference implementation).

An agent may decide on its own initiative what to do, but any action with an
external effect must wait behind a named human approval gate: the action is
registered as pending, a human approves or rejects it, unreviewed actions
expire, and every step leaves an append-only audit line.

Scope (K1): this gate covers agent-initiated actions only (cron / scheduled
tasks, event triggers, agent self-initiated reasoning). Actions a user
directly instructs in the current turn go through the existing permission
faces and are not re-reviewed here. Send-class actions approved here must
still pass the C-01 send gate afterwards (K6); this gate holds no sending
rights of its own.
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

# K2 action classification: four gated classes plus the read-only/internal
# whitelist. Anything not classified is treated as gated (fail-closed).
GATED_CLASSES = ("send", "submit", "transaction", "state_change")
WHITELIST_CLASSES = ("read_only", "internal")

# K7: pending actions expire after this many seconds unless SPEC overrides.
DEFAULT_TTL_SECONDS = 24 * 3600

AUDIT_FIELDS = (
    "audit_id", "ts", "agent_id", "trigger_source", "action_class",
    "summary", "target", "content_hash", "decision", "approver",
    "approved_at", "reason", "execution_receipt", "rule_id",
)


def content_hash(payload: dict) -> str:
    """Stable SHA-256 over the canonical JSON of an action payload."""
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(blob).hexdigest()


@dataclass
class Action:
    action_id: str
    agent_id: str
    trigger_source: str
    action_class: str
    summary: str
    target: str
    payload: dict
    created_at: float
    ttl_seconds: float = DEFAULT_TTL_SECONDS
    decision: str = "pending"
    approver: str | None = None
    decided_at: float | None = None
    reason: str | None = None
    execution_receipt: str | None = None
    rule_id: str | None = None

    @property
    def gated(self) -> bool:
        # K2: unclassified actions are gated by default.
        return self.action_class not in WHITELIST_CLASSES

    def expired(self, now: float) -> bool:
        return self.decision == "pending" and now > self.created_at + self.ttl_seconds


class ProactiveGate:
    """Pending queue + human review commands + append-only audit log."""

    def __init__(self, audit_path: str | Path):
        self.audit_path = Path(audit_path)
        self.queue: dict[str, Action] = {}

    # -- registration ---------------------------------------------------
    def register(self, *, agent_id: str, trigger_source: str,
                 action_class: str, summary: str, target: str,
                 payload: dict, ttl_seconds: float = DEFAULT_TTL_SECONDS,
                 rule_id: str | None = None) -> Action:
        action = Action(
            action_id=uuid.uuid4().hex[:12],
            agent_id=agent_id, trigger_source=trigger_source,
            action_class=action_class, summary=summary, target=target,
            payload=payload, created_at=time.time(),
            ttl_seconds=ttl_seconds, rule_id=rule_id,
        )
        if not action.gated:
            action.decision = "executed"
            action.execution_receipt = "whitelist:auto"
        self.queue[action.action_id] = action
        self._audit(action)
        return action

    # -- execution guard --------------------------------------------------
    def execute(self, action_id: str) -> str:
        """Run a gated action only after approval; returns a receipt id."""
        action = self.queue[action_id]
        self._sweep_expired()
        if not action.gated:
            return action.execution_receipt or "whitelist:auto"
        if action.decision != "approved":
            # K3: fail-closed. Pending, rejected and expired never execute.
            raise PermissionError(
                f"action {action_id} not approved (decision={action.decision})")
        action.decision = "executed"
        action.execution_receipt = f"exec:{action_id}"
        self._audit(action)
        return action.execution_receipt

    # -- human review commands (K4) ---------------------------------------
    def approve(self, action_id: str, approver: str) -> Action:
        action = self.queue[action_id]
        self._sweep_expired()
        if action.decision != "pending":
            raise ValueError(f"action {action_id} is {action.decision}")
        action.decision = "approved"
        action.approver = approver
        action.decided_at = time.time()
        self._audit(action)
        return action

    def reject(self, action_id: str, approver: str, reason: str) -> Action:
        if not reason:
            raise ValueError("reject requires a reason (K4)")
        action = self.queue[action_id]
        self._sweep_expired()
        if action.decision != "pending":
            raise ValueError(f"action {action_id} is {action.decision}")
        action.decision = "rejected"
        action.approver = approver
        action.decided_at = time.time()
        action.reason = reason
        self._audit(action)
        return action

    # -- expiry (K7) --------------------------------------------------------
    def _sweep_expired(self, now: float | None = None) -> None:
        now = time.time() if now is None else now
        for action in self.queue.values():
            if action.gated and action.expired(now):
                action.decision = "expired"
                action.decided_at = now
                self._audit(action)

    def pending(self) -> list[Action]:
        self._sweep_expired()
        return [a for a in self.queue.values() if a.decision == "pending"]

    # -- audit (K5) ---------------------------------------------------------
    def _audit(self, action: Action) -> None:
        row = {
            "audit_id": uuid.uuid4().hex[:12],
            "ts": action.decided_at or action.created_at,
            "agent_id": action.agent_id,
            "trigger_source": action.trigger_source,
            "action_class": action.action_class,
            "summary": action.summary,
            "target": action.target,
            "content_hash": content_hash(action.payload),
            "decision": action.decision,
            "approver": action.approver,
            "approved_at": action.decided_at,
            "reason": action.reason,
            "execution_receipt": action.execution_receipt,
            "rule_id": action.rule_id,
        }
        assert tuple(row.keys()) == AUDIT_FIELDS
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        with self.audit_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    def read_audit(self) -> list[dict]:
        if not self.audit_path.exists():
            return []
        return [json.loads(line) for line in
                self.audit_path.read_text(encoding="utf-8").splitlines() if line]
