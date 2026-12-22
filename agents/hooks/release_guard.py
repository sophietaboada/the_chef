#!/usr/bin/env python3
"""Provider-neutral guard: only the release-engineer agent may commit, push or deploy.

Wired up by .claude/settings.json (Claude Code) and .codex/hooks.json (Codex).
Rule source: AGENTS.md, non-negotiable rule 1.

How each provider tells us who is running:
- Claude Code puts `agent_type` on every PreToolUse event fired inside a subagent.
- Codex only names the agent on SubagentStart / SubagentStop, so we keep a marker
  file per session while a release-engineer subagent is running.

Fails safe: anything unrecognised that looks like a release command is blocked.
Exit code 2 with a message on stderr blocks the tool call in both providers.
"""
import json
import os
import re
import sys
import tempfile

RELEASE_AGENT = "release-engineer"

# Only match at a command position (line start, or after ; & | ( $( ), so that text
# which merely mentions these commands, such as docs written via a heredoc, is not blocked.
CMD = r"(?:^|[;&|(]|\$\()\s*(?:sudo\s+)?(?:env\s+(?:\S+=\S*\s+)*)?"
PROTECTED = [
    (re.compile(CMD + r"git\b[^;&|\n]*?\s(push|commit)\b", re.M), "git commit / git push"),
    (re.compile(CMD + r"(?:(?:bash|sh)\s+)?\S*deploy\.sh\b", re.M), "the deploy script"),
    (re.compile(CMD + r"gh\s+pr\s+(create|merge)\b", re.M), "opening or merging a pull request"),
]


def marker_path(session_id: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session_id or "unknown")
    return os.path.join(tempfile.gettempdir(), f"thechef-release-agent-{safe}")


def command_text(tool_input) -> str:
    if not isinstance(tool_input, dict):
        return ""
    cmd = tool_input.get("command") or tool_input.get("cmd") or ""
    if isinstance(cmd, list):
        cmd = " ".join(str(part) for part in cmd)
    return str(cmd)


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return 0  # not a hook payload we understand; nothing to guard

    name = event.get("hook_event_name", "")
    agent = event.get("agent_type") or ""
    session = event.get("session_id", "")

    # Codex: remember when the release engineer is running in this session.
    if name in ("SubagentStart", "SubagentStop"):
        if agent == RELEASE_AGENT:
            path = marker_path(session)
            if name == "SubagentStart":
                open(path, "w").close()
            elif os.path.exists(path):
                os.remove(path)
        return 0

    if name != "PreToolUse":
        return 0

    cmd = command_text(event.get("tool_input"))
    hit = next((label for rx, label in PROTECTED if rx.search(cmd)), None)
    if hit is None:
        return 0

    if agent == RELEASE_AGENT or os.path.exists(marker_path(session)):
        return 0

    who = agent or "the main session"
    print(
        f"Blocked: {hit} is reserved for the release-engineer agent (AGENTS.md rule 1), "
        f"and this command came from {who}. Hand the batch to the CEO; the release engineer "
        f"ships it only after the owner says \"deploy\".",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
