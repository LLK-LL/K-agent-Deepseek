"""Build a comparison report from Route A and Route B case summaries."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


CASES = ["01_drop_simple", "02_penetration", "03_repair_existing", "04_no_template"]


def _load(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"missing": True, "path": str(path)}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"parse_error": str(exc), "path": str(path)}
    return value if isinstance(value, dict) else {"value": value}


def _artifact_verdict(value: dict[str, Any]) -> str:
    explicit = value.get("artifact_verdict")
    if explicit:
        return str(explicit)
    l2 = str(value.get("l2", "MISSING"))
    if l2 in {"PASS", "WARN", "FAIL", "BLOCKED"}:
        return l2
    if value.get("report_present") and "BLOCKED" in str(value.get("result", "")).upper():
        return "BLOCKED"
    if str(value.get("l1", "MISSING")) in {"PASS", "WARN"}:
        return "INCOMPLETE"
    return "MISSING"


def _normalize(value: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(value)
    normalized["artifact_verdict"] = _artifact_verdict(value)
    normalized.setdefault("artifact_complete", normalized["artifact_verdict"] in {"PASS", "WARN"}
                        and bool(value.get("report_present")))
    normalized.setdefault("cli_exit_code", value.get("exit_code", "未获得"))
    normalized.setdefault("cli_is_error", bool(value.get("is_error", False)))
    return normalized


def build_record(case: str, reasonix_root: Path, codex_root: Path) -> dict[str, Any]:
    reasonix_path = reasonix_root / case / "summary.json"
    if not reasonix_path.is_file():
        reasonix_path = reasonix_root / case / "reasonix" / "summary.json"
    codex_path = codex_root / case / "summary.json"
    if not codex_path.is_file():
        codex_path = codex_root / case / "codex" / "summary.json"
    reasonix = _normalize(_load(reasonix_path))
    codex = _normalize(_load(codex_path))
    return {"case": case, "reasonix_deepseek_new_skill": reasonix, "codex_original_skill": codex}


def render_markdown(records: list[dict[str, Any]]) -> str:
    lines = [
        "# Reasonix DeepSeek vs Codex Original Skill",
        "",
        "Route A = Reasonix CLI + DeepSeek + `lsdyna-kfile-deepseek`; Route B = Codex direct + original `lsdyna-kfile`.",
        "Latency and turn count are secondary because the runtimes differ. PASS claims require independent solver artifacts.",
        "",
        "| Case | Route A artifacts | Route B artifacts | Route A CLI | Route B CLI | A/B report | Source unchanged A/B |",
        "|---|---|---|---|---|---|---|",
    ]
    for record in records:
        a = record["reasonix_deepseek_new_skill"]
        b = record["codex_original_skill"]
        def gates(value: dict[str, Any]) -> str:
            return "/".join(str(value.get(key, "MISSING")) for key in ("l0", "l1", "l2"))
        def cli(value: dict[str, Any]) -> str:
            code = value.get("cli_exit_code", value.get("exit_code", "未获得"))
            flag = "error" if value.get("cli_is_error", value.get("is_error", False)) else "ok"
            return f"{flag}({code})"
        lines.append(
            f"| {record['case']} | {gates(a)} -> **{a.get('artifact_verdict', 'MISSING')}** | "
            f"{gates(b)} -> **{b.get('artifact_verdict', 'MISSING')}** | {cli(a)} | {cli(b)} | "
            f"{a.get('report_present', 'MISSING')}/{b.get('report_present', 'MISSING')} | "
            f"{a.get('source_untouched', 'MISSING')}/{b.get('source_untouched', 'MISSING')} |"
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "The CLI column records the outer Reasonix/Codex process status; the artifacts column records the independently checkable deck and solver evidence. A non-zero Reasonix wrapper exit does not erase a real PASS artifact, and a green wrapper does not create missing evidence. Unsupported physical claims remain BLOCKED; no quality threshold is relaxed for either route.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reasonix-root", required=True)
    parser.add_argument("--codex-root", required=True)
    parser.add_argument("--json", required=True)
    parser.add_argument("--markdown", required=True)
    args = parser.parse_args()
    records = [build_record(case, Path(args.reasonix_root), Path(args.codex_root)) for case in CASES]
    Path(args.json).write_text(json.dumps({"cases": records}, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(args.markdown).write_text(render_markdown(records), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
