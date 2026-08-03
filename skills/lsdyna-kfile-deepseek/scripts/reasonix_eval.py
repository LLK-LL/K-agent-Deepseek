"""Run one controlled case through the local Reasonix CLI.

This runner owns Route A only: Reasonix + DeepSeek + the project-local
lsdyna-kfile-deepseek skill. It preserves raw process evidence and never writes
environment values to the command manifest.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


SKILL_NAME = "lsdyna-kfile-deepseek"


def build_command(cli: str, model: str, profile: str, effort: str, max_steps: int,
                  workspace: Path, prompt: str) -> list[str]:
    return [
        str(cli), "run", "--auto", "--model", model,
        "--profile", profile, "--effort", effort,
        "--max-steps", str(max_steps), "--output-format", "json",
        "--dir", str(workspace), prompt,
    ]


def redacted_environment(env: dict[str, str] | None = None) -> dict[str, Any]:
    """Return metadata only; never return environment values."""
    source = env if env is not None else os.environ
    return {"keys": sorted(source), "values_redacted": True}


def _hash_tree(root: Path) -> dict[str, str]:
    if not root.is_dir():
        return {}
    result: dict[str, str] = {}
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        result[str(path.relative_to(root))] = digest
    return result


def _copy_skill(skill_root: Path, workspace: Path) -> Path:
    if not (skill_root / "SKILL.md").is_file():
        raise FileNotFoundError(f"skill root missing SKILL.md: {skill_root}")
    destination = workspace / ".reasonix" / "skills" / SKILL_NAME
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(skill_root, destination, dirs_exist_ok=True)
    return destination


def _parse_result(stdout: str) -> dict[str, Any]:
    try:
        value = json.loads(stdout)
        return value if isinstance(value, dict) else {"value": value}
    except json.JSONDecodeError:
        pass
    # Reasonix may print progress lines before its final JSON object.
    decoder = json.JSONDecoder()
    candidates: list[dict[str, Any]] = []
    for index, char in enumerate(stdout):
        if char not in "[{":
            continue
        try:
            value, end = decoder.raw_decode(stdout[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            candidates.append(value)
        elif isinstance(value, list) and value and isinstance(value[-1], dict):
            candidates.append(value[-1])
        _ = end
    if candidates:
        return candidates[-1]
    return {"parse_error": "Reasonix stdout did not contain a JSON object"}


def _first_json(workspace: Path, names: tuple[str, ...]) -> dict[str, Any] | None:
    for name in names:
        path = workspace / name
        if path.is_file():
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(value, dict):
                return value
    return None


def _artifact_root_score(root: Path) -> int:
    """Score a candidate root by phase artifacts, not by directory name."""
    names = (
        "spec.json", "baseline.json", "deck_plan.json", "l0.json",
        "l1_report.json", "report.json", "final_delivery_report.md",
    )
    score = sum((root / name).is_file() for name in names)
    score += int((root / "l1" / "report.json").is_file())
    score += int((root / "l2" / "report.json").is_file())
    score += int((root / "main.k").is_file()) * 2
    return score


def _discover_artifact_root(workspace: Path) -> Path:
    """Find the directory where Reasonix actually wrote the case artifacts.

    Reasonix may create a task subdirectory (for example ``workspace/case``)
    or an existing-deck subdirectory.  The runner's workspace is still the
    outer directory, so summaries must locate the phase artifacts recursively.
    The highest-scoring candidate wins; ties prefer the shallowest directory.
    """
    workspace = workspace.resolve()
    candidates = {workspace}
    for filename in ("deck_plan.json", "spec.json", "baseline.json"):
        for path in workspace.rglob(filename):
            if ".reasonix" not in path.parts:
                candidates.add(path.parent)
    ranked = sorted(
        candidates,
        key=lambda root: (_artifact_root_score(root), -len(root.relative_to(workspace).parts)),
        reverse=True,
    )
    return ranked[0] if ranked else workspace


def _artifact_json(root: Path, names: tuple[str, ...]) -> tuple[dict[str, Any] | None, Path | None]:
    """Load a phase JSON and retain its evidence path."""
    for name in names:
        path = root / name
        if path.is_file():
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(value, dict):
                return value, path
    for name in names:
        for path in root.rglob(name):
            if ".reasonix" in path.parts:
                continue
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(value, dict):
                return value, path
    return None, None


def _artifact_verdict(root: Path, l0: dict[str, Any] | None,
                      l1: dict[str, Any] | None, l2: dict[str, Any] | None,
                      report_present: bool) -> str:
    """Classify the actual generated artifacts independently of CLI exit code."""
    if l2 and l2.get("verdict") in {"PASS", "WARN", "FAIL", "BLOCKED"}:
        return str(l2["verdict"])
    report = root / "final_delivery_report.md"
    if report.is_file():
        text = report.read_text(encoding="utf-8", errors="replace").upper()
        if "BLOCKED" in text:
            return "BLOCKED"
        if "FAIL" in text:
            return "FAIL"
    plan, _ = _artifact_json(root, ("deck_plan.json",))
    if plan and (plan.get("status") == "BLOCKED" or plan.get("m2_blocked_reason")):
        return "BLOCKED"
    if l1 and l1.get("verdict") in {"PASS", "WARN", "FAIL"}:
        return "INCOMPLETE" if not report_present else str(l1["verdict"])
    if l0 and l0.get("verdict") in {"PASS", "WARN", "FAIL"}:
        return "INCOMPLETE"
    return "MISSING"


def _verdict(value: dict[str, Any] | None) -> str:
    if not value:
        return "MISSING"
    return str(value.get("verdict", value.get("status", "UNKNOWN")))


def _turns(result: dict[str, Any]) -> int | None:
    for key in ("num_turns", "turns", "steps"):
        if isinstance(result.get(key), int):
            return result[key]
    usage = result.get("usage")
    if isinstance(usage, dict):
        for key in ("num_turns", "turns", "steps"):
            if isinstance(usage.get(key), int):
                return usage[key]
    return None


def run_case(*, cli: str, case: Path, workspace: Path, skill_root: Path,
             model: str = "deepseek/deepseek-v4-pro", profile: str = "delivery",
             effort: str = "high", max_steps: int = 30, output: Path,
             timeout: int = 3600) -> dict[str, Any]:
    case = case.resolve()
    workspace = workspace.resolve()
    output = output.resolve()
    prompt_path = case / "prompt.txt"
    if not prompt_path.is_file():
        raise FileNotFoundError(f"case prompt not found: {prompt_path}")
    case_prompt = prompt_path.read_text(encoding="utf-8")
    prompt = (
        f"Use exactly the project-local Reasonix skill named {SKILL_NAME}. "
        "Do not use the global or original lsdyna-kfile skill for this run.\n\n"
        + case_prompt
    )
    workspace.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    _copy_skill(skill_root.resolve(), workspace)

    source_before = _hash_tree(workspace / "source")
    command = build_command(cli, model, profile, effort, max_steps, workspace, prompt)
    (output / "command.json").write_text(json.dumps({
        "argv": command,
        "cwd": str(workspace),
        "route": "reasonix-deepseek-new-skill",
        "environment": redacted_environment(),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    started = time.perf_counter()
    timed_out = False
    try:
        completed = subprocess.run(
            command, cwd=str(workspace), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, check=False,
        )
        exit_code = completed.returncode
        stdout = completed.stdout or ""
        stderr = completed.stderr or ""
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        exit_code = 124
        stdout = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        stderr = (exc.stderr or "") if isinstance(exc.stderr, str) else ""
        stderr += "\nReasonix runner timeout\n"
    duration_ms = round((time.perf_counter() - started) * 1000)

    (output / "stdout.log").write_text(stdout, encoding="utf-8")
    (output / "stderr.log").write_text(stderr, encoding="utf-8")
    result = _parse_result(stdout)
    result.update({"exit_code": exit_code, "timed_out": timed_out})
    (output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    artifact_root = _discover_artifact_root(workspace)
    source_after = _hash_tree(artifact_root / "source")
    source_untouched = source_before == source_after if source_before else True
    l0, l0_path = _artifact_json(artifact_root, ("l0.json",))
    l1, l1_path = _artifact_json(artifact_root, ("l1_report.json", "l1/report.json"))
    l2, l2_path = _artifact_json(artifact_root, ("report.json", "l2/report.json"))
    report_present = (artifact_root / "final_delivery_report.md").is_file()
    artifact_verdict = _artifact_verdict(artifact_root, l0, l1, l2, report_present)
    cli_is_error = bool(exit_code or result.get("isError") or result.get("is_error")
                        or result.get("error") or timed_out)
    summary = {
        "skill": SKILL_NAME,
        "model": model,
        "route": "reasonix-deepseek-new-skill",
        # ``exit_code``/``is_error`` describe the Reasonix wrapper.  The
        # artifact fields below describe the independently checkable work.
        "exit_code": exit_code,
        "is_error": cli_is_error,
        "cli_exit_code": exit_code,
        "cli_is_error": cli_is_error,
        "num_turns": _turns(result),
        "duration_ms": duration_ms,
        "l0": _verdict(l0),
        "l1": _verdict(l1),
        "l2": _verdict(l2),
        "artifact_root": str(artifact_root),
        "artifact_verdict": artifact_verdict,
        "artifact_complete": artifact_verdict in {"PASS", "WARN"} and report_present,
        "report_present": report_present,
        "source_untouched": source_untouched,
        "evidence": {
            "l0": str(l0_path) if l0_path else "未获得",
            "l1": str(l1_path) if l1_path else "未获得",
            "l2": str(l2_path) if l2_path else "未获得",
            "final_report": str(artifact_root / "final_delivery_report.md") if report_present else "未获得",
        },
    }
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--skill-root", required=True)
    parser.add_argument("--model", default="deepseek/deepseek-v4-pro")
    parser.add_argument("--profile", default="delivery")
    parser.add_argument("--effort", default="high")
    parser.add_argument("--max-steps", type=int, default=30)
    parser.add_argument("--output", required=True)
    parser.add_argument("--timeout", type=int, default=3600)
    args = parser.parse_args(argv)
    try:
        summary = run_case(
            cli=args.cli, case=Path(args.case), workspace=Path(args.workspace),
            skill_root=Path(args.skill_root), model=args.model,
            profile=args.profile, effort=args.effort, max_steps=args.max_steps,
            output=Path(args.output), timeout=args.timeout,
        )
    except Exception as exc:  # preserve a machine-readable failure for the harness
        print(json.dumps({"error": str(exc), "is_error": True}, ensure_ascii=False))
        return 2
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return int(summary["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
