import json
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gate.proactive_gate import AUDIT_FIELDS, ProactiveGate  # noqa: E402


@pytest.fixture()
def gate(tmp_path):
    return ProactiveGate(tmp_path / "audit.jsonl")


def _reg(gate, cls="send", **kw):
    return gate.register(agent_id="demo-agent",
                         trigger_source="cron:morning-brief",
                         action_class=cls, summary="demo action",
                         target="synthetic", payload={"body": "x"}, **kw)


def test_k2_gated_classes_pending_and_whitelist_free(gate):
    for cls in ("send", "submit", "transaction", "state_change", "unknown-x"):
        a = _reg(gate, cls)
        assert a.decision == "pending"
    for cls in ("read_only", "internal"):
        a = _reg(gate, cls)
        assert a.decision == "executed"


def test_k3_unapproved_never_executes(gate):
    a = _reg(gate)
    with pytest.raises(PermissionError):
        gate.execute(a.action_id)


def test_k4_approve_then_execute_and_reject_needs_reason(gate):
    a = _reg(gate)
    gate.approve(a.action_id, approver="jiahui")
    assert gate.execute(a.action_id) == f"exec:{a.action_id}"
    b = _reg(gate)
    with pytest.raises(ValueError):
        gate.reject(b.action_id, approver="jiahui", reason="")
    gate.reject(b.action_id, approver="jiahui", reason="not today")
    with pytest.raises(PermissionError):
        gate.execute(b.action_id)


def test_k5_audit_rows_carry_all_fields_and_hash(gate, tmp_path):
    a = _reg(gate)
    gate.approve(a.action_id, approver="jiahui")
    rows = gate.read_audit()
    assert len(rows) == 2
    for row in rows:
        assert tuple(row.keys()) == AUDIT_FIELDS
        assert len(row["content_hash"]) == 64
    assert rows[-1]["decision"] == "approved"


def test_k7_pending_expires_and_cannot_execute(gate):
    a = _reg(gate, ttl_seconds=0.05)
    time.sleep(0.08)
    assert gate.pending() == []
    assert a.decision == "expired"
    with pytest.raises(PermissionError):
        gate.execute(a.action_id)
