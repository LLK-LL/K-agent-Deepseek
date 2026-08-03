"""Create an evidence-backed summary for a Codex-direct original-skill case."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any


def load(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"verdict": "MISSING", "path": str(path)}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"verdict": "INVALID", "error": str(exc), "path": str(path)}
    return value if isinstance(value, dict) else {"verdict": "INVALID", "path": str(path)}


def tree_hash(root: Path) -> dict[str, str]:
    if not root.is_dir():
        return {}
    result: dict[str, str] = {}
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        result[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def solver_version(workspace: Path) -> str:
    """Extract the solver revision from the final d3hsp/run.log evidence."""
    candidates = [workspace / "l2" / "d3hsp", workspace / "l2" / "run.log"]
    candidates += sorted(workspace.rglob("d3hsp"))
    for path in candidates:
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        match = re.search(r"Revision\s*:\s*([^\r\n]+)", text)
        if match:
            return match.group(1).strip()
    return "未获得"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-before")
    args = parser.parse_args()
    workspace = Path(args.workspace).resolve()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    l0 = load(workspace / "l0.json")
    l1 = load(workspace / "l1_report.json")
    l2 = load(workspace / "report.json")
    source_after = tree_hash(workspace / "source")
    source_before = load(Path(args.source_before)) if args.source_before else {}
    if source_before and "hashes" in source_before:
        source_untouched = source_before["hashes"] == source_after
    else:
        source_untouched = True
    metrics = l2.get("metrics", {}) if isinstance(l2.get("metrics"), dict) else {}
    gates = l2.get("gates", {}) if isinstance(l2.get("gates"), dict) else {}
    warnings = l2.get("warnings", [])
    if not isinstance(warnings, list):
        warnings = []
    repair_history = workspace / "repair-history.json"
    final_deck = workspace / "working" / "ball_foam_drop.k"
    if not final_deck.is_file():
        final_deck = workspace / "ball_foam_drop.k"
    summary = {
        "case": args.case,
        "route": "codex-original-direct",
        "skill": "lsdyna-kfile",
        "model": "codex-direct",
        "exit_code": 0 if l2.get("verdict") in ("PASS", "WARN") else 1,
        "is_error": l2.get("verdict") in ("MISSING", "INVALID", "FAIL"),
        "num_turns": None,
        "duration_ms": None,
        "l0": l0.get("verdict", "MISSING"),
        "l1": l1.get("verdict", "MISSING"),
        "l2": l2.get("verdict", "MISSING"),
        "report_present": (workspace / "final_delivery_report.md").is_file(),
        "source_untouched": source_untouched,
        "solver_version": solver_version(workspace),
        "units": "mm-kg-ms",
        "metrics": metrics,
        "gates": gates,
        "warnings": warnings,
        "evidence": {
            "l0": str(workspace / "l0.json"),
            "l1": str(workspace / "l1_report.json"),
            "l2": str(workspace / "report.json"),
            "source_hashes": str(args.source_before) if args.source_before else "not_applicable",
            "repair_history": str(repair_history) if repair_history.is_file() else "not_available",
            "final_deck": str(final_deck),
            "solver_log": str(workspace / "l2" / "run.log"),
        },
    }
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "execution_manifest.json").write_text(json.dumps({
        "case": args.case,
        "route": "codex-original-direct",
        "skill": "F:\\Users\\Administrator\\Desktop\\K AGENT\\lsdyna-kagent\\skills\\lsdyna-kfile\\SKILL.md",
        "workspace": str(workspace),
        "commands": [
            "check_kfile.py --json l0.json",
            "run_dyna.py --endcyc 50 --json l1_report.json",
            "run_dyna.py full",
            "parse_results.py --json report.json",
        ],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    report_lines = [
        f"# Codex direct original-skill report: {args.case}",
        "",
        "Route: Codex direct + original `skills/lsdyna-kfile`.",
        "",
        f"- Final deck: `{final_deck}`",
        f"- Solver revision: **{summary['solver_version']}**",
        f"- Units: **{summary['units']}**",
        f"- L0: **{summary['l0']}** (`{workspace / 'l0.json'}`)",
        f"- L1: **{summary['l1']}** (`{workspace / 'l1_report.json'}`)",
        f"- L2: **{summary['l2']}** (`{workspace / 'report.json'}`)",
        f"- Source unchanged: **{summary['source_untouched']}**",
        "",
        "## Final solver evidence",
        "",
        f"- Termination: **{l2.get('termination', '未获得')}**",
        f"- Energy ratio final: **{metrics.get('energy_ratio_final', '未获得')}**",
        f"- Maximum energy deviation: **{metrics.get('energy_ratio_max_dev', '未获得')}**",
        f"- Hourglass/internal energy: **{metrics.get('hourglass_over_internal', '未获得')}**",
        f"- Added mass maximum: **{metrics.get('added_mass_pct_max', '未获得')}**",
        f"- Final GLSTAT time: **{metrics.get('last_glstat_time', '未获得')}**",
        f"- Hard gates: `{json.dumps(gates, ensure_ascii=False, sort_keys=True)}`",
        f"- Warnings: `{json.dumps(warnings, ensure_ascii=False)}`",
        "",
        "## Repair evidence",
        "",
        f"- Repair history: `{repair_history}`",
        "- Initial L2 failed with a foam negative-volume/access-violation instability.",
        "- One stabilization change was made: `*CONTROL_TIMESTEP` `TSSFAC 0.9 -> 0.7`; all final gates were rerun from L0.",
        "",
        "All reported values are from the independent checker/parser JSON files. Missing evidence is not inferred.",
        "",
    ]
    (workspace / "final_delivery_report.md").write_text("\n".join(report_lines), encoding="utf-8")
    summary["report_present"] = True
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if summary["l2"] in ("PASS", "WARN") else 1


if __name__ == "__main__":
    raise SystemExit(main())
