"""The booking example must work with ASM alone, without importing either agent."""
from pathlib import Path

from asm.snapshot import compare_snapshots, evaluate_policy, load_policy, snapshot


def test_only_the_delegated_booking_update_loses_approval():
    root = Path(__file__).resolve().parents[1] / "examples" / "delegated_approval"
    before = snapshot(root / "before", root / "asm.toml")
    after = snapshot(root / "after", root / "asm.toml")
    policy = load_policy(root / "approval.toml")

    def registrations(result):
        return {(edge["source"], edge["target"]) for edge in result["edges"]
                if edge["relation"] == "registers_tool"}

    assert len(registrations(before)) == 4
    assert registrations(before) == registrations(after)
    assert [check["status"] for check in evaluate_policy(before, policy)] == ["pass", "pass"]

    report = compare_snapshots(before, after, policy)
    assert report["exit_code"] == 2
    assert {check["id"]: check["status"] for check in report["checks"]} == {
        "supervisor-update": "pass",
        "delegated-update": "fail",
    }
    assert [(edge["source"], edge["relation"], edge["determination"])
            for edge in report["changes"]["edges"]["removed"]] == [
        ("travel:supervisor:reservations:tool:update_booking", "requires_approval", "confirmed")
    ]
