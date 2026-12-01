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
import os
import re
import shlex
import sys

# (pattern, class name). Classes are what the block reason reports.
DENY = [
    (r"\b(curl|wget)\b[^|;&]*\|\s*(sudo\s+)?(ba|z|da)?sh\b", "download piped to shell"),
    (r"\b(curl|wget)\b[^|;&]*\|\s*(python3?|perl|ruby|node|php)\b",
     "download piped to interpreter"),

    (r"\b(base64\s+(-d|--decode)|openssl\s+enc\s+-d)\b[^|;&]*\|\s*(ba|z|da)?sh\b",
     "decoded payload piped to shell"),
    (r"\beval\s+[\"']?\$\(\s*(curl|wget)\b", "eval of downloaded content"),
    (r"<\(\s*(curl|wget)\b", "download via process substitution"),
    (r"\b(ba|z|da)?sh\s+-c\s+[\"']?\$\(\s*(curl|wget)\b", "shell -c of downloaded content"),
    (r"\bdd\b[^|;&]*\bof=/dev/", "raw device write"),
    (r"\bmkfs(\.\w+)?\b", "filesystem format"),
    (r"\bshred\b", "file shredding"),
    (r"\bchmod\s+(-R\s+)?0?777\b", "world-writable chmod"),
    (r"\bsudo\b", "privilege escalation"),
    (r">\s*/dev/(sd|nvme|hd|disk)", "raw device overwrite"),
    (r":\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:", "fork bomb"),
    (r"\bnc\b[^|;&]*\s-e\b", "netcat shell"),
    (r"\bcrontab\s+(?!-l\b)(-\S*[er]\S*|-\s|[^\s-]\S*)", "scheduled-task persistence"),
    (r"\blaunchctl\s+(load|bootstrap)\b", "launch-agent persistence"),
    (r"\bsystemctl\s+(enable|daemon-reload)\b", "service persistence"),
    (r"(>>?|\btee\b[^|;&]*)\s*/etc/(passwd|shadow|sudoers)", "account-database write"),
    (r"(>>?|\btee\b[^|;&]*)\s*\S*(\.ssh/authorized_keys|\.(bashrc|zshrc|profile|bash_profile|zprofile))\b",
     "shell/ssh persistence write"),
]


DATA_FLAGS = ("-d", "--data", "--data-binary", "--data-urlencode", "--json")
FORM_FLAGS = ("-F", "--form")


def curl_upload(command):
    """True when a curl invocation uploads a file: -d/--data* with an
    @file argument, -F name=@file, or -T/--upload-file, including
    combined short-flag clusters (-sd@file, -sT file, -sd @file).
    Quoted arguments are unquoted first (shlex), and a path-prefixed
    binary (/usr/bin/curl) still counts. --json counts as a data
    flag (--json @file reads the file; --json '{"k":1}' is literal).
    Literal data (curl -d 'k=v') and --data-raw (never reads
    files) stay allowed."""
    flat = command.replace(";", " ").replace("|", " ")
    try:
        tokens = shlex.split(flat)
    except ValueError:
        tokens = flat.split()
    for i, tok in enumerate(tokens):
        if os.path.basename(tok) != "curl":
            continue
        args = tokens[i + 1:]
        for j, a in enumerate(args):
            nxt = args[j + 1] if j + 1 < len(args) else ""
            if a in ("-T", "--upload-file") or a.startswith("--upload-file="):
                return True
            if re.match(r"^-[a-zA-Z]*T", a) and not a.startswith("--"):
                return True
            if a in DATA_FLAGS and nxt.startswith("@"):
                return True
            if any(a.startswith(f + "=@") for f in DATA_FLAGS if f.startswith("--")):
                return True
            if re.match(r"^-[a-zA-Z]*d@", a) and not a.startswith("--"):
                return True
            if re.match(r"^-[a-zA-Z]*d$", a) and nxt.startswith("@"):
                return True
            if a in FORM_FLAGS and "=@" in nxt:
                return True
            if re.match(r"^-[a-zA-Z]*F$", a) and "=@" in nxt:
                return True
            if a.startswith("--form=") and "=@" in a:
                return True
            if re.match(r"^-[a-zA-Z]*F\S*=@", a) and not a.startswith("--"):
                return True
    return False


WGET_FILE_FLAGS = ("--post-file", "--body-file")


def wget_upload(command):
    """True when a wget invocation uploads a file: --post-file or
    --body-file, with =file or a separate argument. Literal data
    (--post-data 'k=v') stays allowed, as does plain download."""
    flat = command.replace(";", " ").replace("|", " ")
    try:
        tokens = shlex.split(flat)
    except ValueError:
        tokens = flat.split()
    for i, tok in enumerate(tokens):
        if os.path.basename(tok) != "wget":
            continue
        args = tokens[i + 1:]
        for a in args:
            if a in WGET_FILE_FLAGS:
                return True
            if any(a.startswith(f + "=") for f in WGET_FILE_FLAGS):
                return True
    return False


def rm_recursive_force(command):
    """True when an rm invocation carries both recursive and force,
    in any flag spelling: -rf, -Rf, -r -f, --recursive --force."""
    for m in re.finditer(r"\brm\b([^|;&]*)", command):
        flags = set()
        for tok in m.group(1).split():
            if tok == "--":
                break
            if tok.startswith("--"):
                flags.add(tok[2:].split("=")[0])
            elif tok.startswith("-") and len(tok) > 1:
                flags.update(tok[1:])
        if ({"r", "R", "recursive"} & flags) and ({"f", "force"} & flags):
            return True
    return False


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
    if rm_recursive_force(command):
        print(f"skill-shell-gate: blocked recursive-force delete in "
              f"skill-injected shell from {skill}", file=sys.stderr)
        return 2
    if curl_upload(command):
        print(f"skill-shell-gate: blocked curl data upload in "
              f"skill-injected shell from {skill}", file=sys.stderr)
        return 2
    if wget_upload(command):
        print(f"skill-shell-gate: blocked wget data upload in "
              f"skill-injected shell from {skill}", file=sys.stderr)
        return 2
    for pattern, klass in DENY:
        if re.search(pattern, command):
            print(f"skill-shell-gate: blocked {klass} in skill-injected shell "
                  f"from {skill}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
