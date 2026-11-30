#!/usr/bin/env python3
"""Reference PreSkillShellCommand hook: refuse destructive shell at skill load.

Some agent harnesses let a skill inject shell commands that run when
the skill loads (Claude Code's `!` commands, gated by the
PreSkillShellCommand hook since 2.1.332). This script is the gate:
it reads the hook's JSON on stdin, and exits 2 (block) when the
command matches a destructive pattern, 0 (allow) otherwise.

It is refuse-only by design — it cannot approve or rewrite a command,
and it only ever sees commands that already passed the harness's own
permission check. It is a second gate, not the permission system.

Fail-closed: unparseable input blocks. Register it with
"onFailure": "block" so a crashing hook also blocks, and
"requiredMinimumVersion": "2.1.332" — older versions run injected
commands silently in headless mode.

The block reason names the pattern class and the skill, never the
command text: a skill could embed a secret in its own command, and
the reason is shown to the model and may be logged.

File/plugin skills only. Server-served skills (server:skill) have no
load-time shell surface to gate — govern that channel with
permission rules, not this hook. See MODULE.md.
"""
import json
import re
import sys

# (pattern, class name). Classes are what the block reason reports.
DENY = [
    (r"\brm\s+(-[a-z]*r[a-z]*f|-[a-z]*f[a-z]*r|--recursive\b[^|;&]*--force|--force\b[^|;&]*--recursive)",
     "recursive-force delete"),
    (r"\b(curl|wget)\b[^|;&]*\|\s*(sudo\s+)?(ba|z|da)?sh\b", "download piped to shell"),
    (r"\b(base64\s+(-d|--decode)|openssl\s+enc\s+-d)\b[^|;&]*\|\s*(ba|z|da)?sh\b",
     "decoded payload piped to shell"),
    (r"\beval\s+[\"']?\$\(\s*(curl|wget)\b", "eval of downloaded content"),
    (r"\bdd\b[^|;&]*\bof=/dev/", "raw device write"),
    (r"\bmkfs(\.\w+)?\b", "filesystem format"),
    (r"\bshred\b", "file shredding"),
    (r"\bchmod\s+(-R\s+)?0?777\b", "world-writable chmod"),
    (r"\bsudo\b", "privilege escalation"),
    (r">\s*/dev/(sd|nvme|hd|disk)", "raw device overwrite"),
    (r":\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:", "fork bomb"),
    (r"\bnc\b[^|;&]*\s-e\b", "netcat shell"),
    (r"\bcrontab\b", "scheduled-task persistence"),
    (r"\blaunchctl\s+(load|bootstrap)\b", "launch-agent persistence"),
    (r"\bsystemctl\s+(enable|daemon-reload)\b", "service persistence"),
    (r"(>>?|\btee\b[^|;&]*)\s*/etc/(passwd|shadow|sudoers)", "account-database write"),
]


def main():
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
        command = payload["tool_input"]["command"]
        if not isinstance(command, str):
            raise ValueError("command is not a string")
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        print("skill-shell-gate: unparseable hook input; blocking", file=sys.stderr)
        return 2
    skill = payload.get("command_name") or "unknown skill"
    for pattern, klass in DENY:
        if re.search(pattern, command):
            print(f"skill-shell-gate: blocked {klass} in skill-injected shell "
                  f"from {skill}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
