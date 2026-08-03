#!/usr/bin/env bash
set -euo pipefail

SOURCE_ROOT="${SOURCE_ROOT:-}"
REASONIX_SKILLS_ROOT="${REASONIX_SKILLS_ROOT:-${XDG_CONFIG_HOME:-$HOME/.config}/reasonix/skills}"
REASONIX_EXECUTABLE="${REASONIX_EXECUTABLE:-}"
SKIP_MCP_SETUP="${SKIP_MCP_SETUP:-0}"
TEMP_ROOT=""

cleanup() {
  if [[ -n "$TEMP_ROOT" && -d "$TEMP_ROOT" ]]; then
    rm -rf -- "$TEMP_ROOT"
  fi
}
trap cleanup EXIT

if [[ -z "$SOURCE_ROOT" ]]; then
  SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
  if [[ -f "$SCRIPT_DIR/skills/lsdyna-kfile-deepseek/SKILL.md" ]]; then
    SOURCE_ROOT="$SCRIPT_DIR"
  else
    TEMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/k-agent-deepseek.XXXXXX")"
    curl -fsSL 'https://github.com/LLK-LL/K-agent-Deepseek/archive/refs/heads/main.tar.gz' \
      | tar -xz -C "$TEMP_ROOT"
    SOURCE_ROOT="$TEMP_ROOT/K-agent-Deepseek-main"
  fi
fi

SKILL_SOURCE="$SOURCE_ROOT/skills/lsdyna-kfile-deepseek"
if [[ ! -f "$SKILL_SOURCE/SKILL.md" ]]; then
  echo "DeepSeek skill not found under $SKILL_SOURCE" >&2
  exit 1
fi

if [[ -z "$REASONIX_EXECUTABLE" ]]; then
  REASONIX_EXECUTABLE="$(command -v reasonix || command -v reasonix-cli || true)"
fi
if [[ -z "$REASONIX_EXECUTABLE" ]]; then
  echo 'Reasonix CLI was not found. Set REASONIX_EXECUTABLE or install Reasonix.' >&2
  exit 1
fi

PYTHON="$(command -v python3 || command -v python || true)"
if [[ -z "$PYTHON" ]]; then
  echo 'Python 3.8+ was not found.' >&2
  exit 1
fi

DESTINATION="$REASONIX_SKILLS_ROOT/lsdyna-kfile-deepseek"
mkdir -p "$DESTINATION"
cp -R "$SKILL_SOURCE"/. "$DESTINATION"/

if [[ "$SKIP_MCP_SETUP" != '1' ]]; then
  OUTPUT="$($PYTHON "$DESTINATION/scripts/setup_academic_mcp.py" ensure \
    --client reasonix --executable "$REASONIX_EXECUTABLE" \
    --server-dir "$DESTINATION/vendor/academic-search-mcp" --json)" || {
      echo "academic-search MCP setup failed: $OUTPUT" >&2
      exit 1
    }
  echo "academic-search MCP: $OUTPUT"
fi

echo "Installed independent skill: $DESTINATION"
echo "Original skill was not targeted: $REASONIX_SKILLS_ROOT/lsdyna-kfile"
echo 'Set DEEPSEEK_API_KEY in the Reasonix process or credential store; it was not written by this installer.'
echo 'Invoke with:'
echo 'reasonix run --auto --model deepseek/deepseek-v4-pro --profile delivery --effort high "Use lsdyna-kfile-deepseek to build and validate the requested LS-DYNA deck."'
