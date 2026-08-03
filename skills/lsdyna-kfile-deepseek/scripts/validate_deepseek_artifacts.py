"""Validate the phase contract used by the Reasonix/DeepSeek LS-DYNA skill.

The validator is intentionally deterministic and standard-library only.  It checks
artifact shape and phase transitions; solver quality remains the responsibility of
check_kfile.py and parse_results.py.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


PHASES = [
    "INTAKE",
    "SPEC_LOCK",
    "BASELINE_LOCK",
    "PLAN_LOCK",
    "GENERATE",
    "L0",
    "L1",
    "L2",
    "REPAIR",
    "REPORT",
]
PHASE_INDEX = {name: i for i, name in enumerate(PHASES)}
REPAIR_RETURN = {"L0", "L1", "L2", "GENERATE"}
ALLOWED_TRANSITIONS = {
    "INTAKE": {"SPEC_LOCK"},
    "SPEC_LOCK": {"BASELINE_LOCK"},
    "BASELINE_LOCK": {"PLAN_LOCK"},
    "PLAN_LOCK": {"GENERATE"},
    "GENERATE": {"L0", "REPORT"},
    "L0": {"L1", "REPAIR"},
    "L1": {"L2", "REPAIR"},
    "L2": {"REPORT", "REPAIR"},
    "REPAIR": REPAIR_RETURN | {"REPORT"},
    "REPORT": set(),
}


def _load_json(path: Path, errors: list[str]) -> dict[str, Any] | None:
    if not path.is_file():
        errors.append(f"missing JSON artifact: {path.name}")
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"invalid JSON {path.name}: {exc}")
        return None
    if not isinstance(value, dict):
        errors.append(f"JSON root must be an object: {path.name}")
        return None
    return value


def _require_keys(value: dict[str, Any] | None, name: str, keys: tuple[str, ...], errors: list[str]) -> None:
    if value is None:
        return
    for key in keys:
        if key not in value:
            errors.append(f"{name} missing key: {key}")


def _resolve(workspace: Path, raw: str) -> Path:
    value = Path(raw)
    return value if value.is_absolute() else workspace / value


def _check_history(state: dict[str, Any] | None, phase: str, errors: list[str]) -> None:
    if state is None:
        return
    actual = state.get("state", state.get("phase"))
    if actual != phase:
        errors.append(f"state file says {actual!r}, requested phase is {phase!r}")
    history = state.get("history", [])
    if history and not isinstance(history, list):
        errors.append(".deepseek_state.json history must be a list")
        return
    previous = None
    for item in history:
        name = item.get("state") if isinstance(item, dict) else item
        if name not in PHASE_INDEX:
            errors.append(f"unknown phase in history: {name!r}")
            continue
        if previous is not None and name not in ALLOWED_TRANSITIONS.get(previous, set()):
            errors.append(f"invalid phase transition: {previous} -> {name}")
        previous = name


def validate(phase: str, workspace: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    if phase not in PHASE_INDEX:
        return {"valid": False, "phase": phase, "errors": [f"unknown phase: {phase}"], "warnings": []}
    workspace = workspace.resolve()
    state = _load_json(workspace / ".deepseek_state.json", errors)
    _check_history(state, phase, errors)

    spec = baseline = plan = None
    if PHASE_INDEX[phase] >= PHASE_INDEX["SPEC_LOCK"]:
        spec = _load_json(workspace / "spec.json", errors)
        _require_keys(spec, "spec.json", ("schema_version", "state", "route", "units", "task"), errors)
        if spec and spec.get("state") != "SPEC_LOCK":
            errors.append("spec.json state must be SPEC_LOCK")
    if PHASE_INDEX[phase] >= PHASE_INDEX["BASELINE_LOCK"]:
        baseline = _load_json(workspace / "baseline.json", errors)
        _require_keys(baseline, "baseline.json", ("schema_version", "state", "template_applicability", "errors_precheck"), errors)
        if baseline and baseline.get("state") != "BASELINE_LOCK":
            errors.append("baseline.json state must be BASELINE_LOCK")
    if PHASE_INDEX[phase] >= PHASE_INDEX["PLAN_LOCK"]:
        plan = _load_json(workspace / "deck_plan.json", errors)
        _require_keys(plan, "deck_plan.json", ("schema_version", "state", "main_deck", "commands", "gates"), errors)
        if plan and plan.get("state") != "PLAN_LOCK":
            errors.append("deck_plan.json state must be PLAN_LOCK")

    if phase == "GENERATE" or PHASE_INDEX[phase] >= PHASE_INDEX["L0"]:
        blocked = bool(plan and plan.get("status") == "BLOCKED")
        if blocked:
            if not plan.get("blocked_reason"):
                errors.append("blocked plan must include blocked_reason")
            warnings.append("generation is BLOCKED; no main deck is required")
        else:
            main_deck = plan.get("main_deck") if plan else "main.k"
            if not _resolve(workspace, str(main_deck)).is_file():
                errors.append(f"main deck not found: {main_deck}")

    if phase == "L0":
        l0 = _load_json(workspace / "l0.json", errors)
        _require_keys(l0, "l0.json", ("errors", "warnings", "verdict"), errors)
        if l0 and l0.get("errors"):
            errors.append("L0 contains errors; route to REPAIR before L1")
    elif phase == "L1":
        l1 = workspace / "l1_report.json"
        if not l1.is_file():
            l1 = workspace / "l1" / "report.json"
        value = _load_json(l1, errors)
        _require_keys(value, l1.name, ("verdict", "termination"), errors)
        if value and value.get("verdict") == "FAIL":
            errors.append("L1 verdict is FAIL; route to REPAIR before L2")
    elif phase == "L2":
        value = _load_json(workspace / "report.json", errors)
        _require_keys(value, "report.json", ("verdict", "termination"), errors)
    elif phase == "REPAIR":
        decision = _load_json(workspace / "repair_decision.json", errors)
        _require_keys(decision, "repair_decision.json", ("state", "iteration", "decision", "evidence", "diagnosis", "one_change"), errors)
        if decision and decision.get("state") != "REPAIR":
            errors.append("repair_decision.json state must be REPAIR")
        if not (workspace / "repair-history.json").is_file():
            errors.append("missing repair-history.json")
    elif phase == "REPORT":
        report = workspace / "final_delivery_report.md"
        if not report.is_file() or not report.read_text(encoding="utf-8", errors="replace").strip():
            errors.append("final_delivery_report.md is missing or empty")
        if not (workspace / "report.json").is_file() and not (workspace / "research" / "literature-evidence.json").is_file():
            plan_status = plan.get("status") if plan else None
            if plan_status != "BLOCKED":
                errors.append("REPORT needs report.json or research/literature-evidence.json")

    return {
        "valid": not errors,
        "phase": phase,
        "workspace": str(workspace),
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=PHASES)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--json", action="store_true", help="emit a JSON result")
    args = parser.parse_args(argv)
    result = validate(args.phase, Path(args.workspace))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{args.phase}: {'PASS' if result['valid'] else 'FAIL'}")
        for item in result["errors"]:
            print(f"ERROR: {item}")
        for item in result["warnings"]:
            print(f"WARN: {item}")
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
