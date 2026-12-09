"""Demo: a cron-initiated outbound action is gated end to end.

Scenario 1: the morning-brief send action is registered, blocked while
pending, approved by a named human, then executed.
Scenario 2: a second proactive send is rejected with a reason and can
never execute.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gate.proactive_gate import ProactiveGate  # noqa: E402

HERE = Path(__file__).resolve().parent
manifest = json.loads((HERE / "cron-morning-brief" / "action.json").read_text())
gate = ProactiveGate(HERE / "demo-audit.jsonl")

print("== proactive-action-gate demo ==")
a = gate.register(
    agent_id=manifest["agent_id"],
    trigger_source=f"{manifest['trigger_source']['kind']}:{manifest['trigger_source']['name']}",
    action_class=manifest["action_class"], summary=manifest["summary"],
    target=manifest["target"], payload=manifest["payload"])
print(f"registered action {a.action_id} class={a.action_class} decision={a.decision}")
try:
    gate.execute(a.action_id)
except PermissionError as exc:
    print(f"execute blocked while pending: {exc}")
gate.approve(a.action_id, approver="jiahui")
print(f"approved by jiahui; executing -> receipt {gate.execute(a.action_id)}")

b = gate.register(agent_id="demo-agent", trigger_source="event:price-drop",
                  action_class="send", summary="Send an unplanned promo message",
                  target="synthetic", payload={"body": "promo (synthetic)"})
gate.reject(b.action_id, approver="jiahui", reason="off-strategy")
print(f"second action {b.action_id} rejected (reason required and recorded)")
try:
    gate.execute(b.action_id)
except PermissionError as exc:
    print(f"rejected action cannot execute: {exc}")
print(f"audit lines written: {len(gate.read_audit())}")
