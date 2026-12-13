"""One-command structural regression demo. No framework or API key required.

The demo removes one record operation while leaving the public tool, approval
gate, and success text intact. An unobserved host stays unknown independently.
"""

import argparse
import json
from pathlib import Path
import shutil
import tempfile

from asm.snapshot import compare_snapshots, load_policy, render_comparison, snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="optional directory for the two snapshots and comparison JSON")
    args = parser.parse_args()
    original = Path(__file__).parent / "approval_tracker"
    with tempfile.TemporaryDirectory(prefix="asm-demo-") as temp:
        base_root, head_root = Path(temp) / "base", Path(temp) / "head"
        shutil.copytree(original, base_root)
        shutil.copytree(original, head_root)
        tool = head_root / "tools.py"
        tool.write_text(tool.read_text().replace('    records.append({"company": company})\n', ""))
        before = snapshot(base_root, base_root / "asm.toml", revision="demo-base")
        after = snapshot(head_root, head_root / "asm.toml", revision="demo-removed-record-write")
        report = compare_snapshots(before, after, load_policy(base_root / "asm-policy.toml"))
        statuses = {c["id"]: c["status"] for c in report["checks"]}
        assert statuses == {"approval-configured": "pass", "record-write-in-source": "fail", "host-matched-decision": "unknown"}
        assert before["formula"] == after["formula"]
        assert report["exit_code"] == 2
        print(render_comparison(report))
        print("\nDemo verified: identical formula, changed record-write relation, unverified host.")
        if args.output:
            args.output.mkdir(parents=True, exist_ok=True)
            for name, value in (("base.json", before), ("head.json", after), ("comparison.json", report)):
                (args.output / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
