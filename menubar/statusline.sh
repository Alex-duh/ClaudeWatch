#!/usr/bin/env bash
# ClaudeWatch statusline for Claude Code.
# Reads everything from the JSON Claude Code sends, and saves the plan limits to ~/.claude_usage.json for the menu bar app.

# Capture stdin (Claude Code JSON) before the heredoc consumes it
export CLAUDE_JSON
CLAUDE_JSON=$(cat)

# Optional: feed the usagemaxxer skill (https://github.com/Alex-duh/usagemaxxer) if it is installed
[ -f "$HOME/.claude/skills/usagemaxxer/scripts/capture.py" ] && printf '%s' "$CLAUDE_JSON" | python3 "$HOME/.claude/skills/usagemaxxer/scripts/capture.py" 2>/dev/null

python3 - <<'EOF'
import json, os, datetime, subprocess, sys

# Claude Code passes context as JSON via stdin (captured into env var)
try:
    cc = json.loads(os.environ.get("CLAUDE_JSON", "") or "{}")
except Exception:
    cc = {}

model         = cc.get("model",          {}).get("display_name", "")
ctx_pct       = cc.get("context_window", {}).get("used_percentage", None)
ctx_total     = cc.get("context_window", {}).get("context_window",  None)
cost          = cc.get("cost",           {}).get("total_cost_usd",   None)
input_tokens  = cc.get("cost",           {}).get("input_tokens",     None)
output_tokens = cc.get("cost",           {}).get("output_tokens",    None)
cwd           = cc.get("workspace",      {}).get("current_dir",      "")

# Git branch + dirty marker from workspace dir
git_info = ""
if cwd and os.path.isdir(cwd):
    try:
        branch = subprocess.check_output(
            ["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"],
            stderr=subprocess.DEVNULL, text=True
        ).strip()
        status = subprocess.check_output(
            ["git", "-C", cwd, "status", "--porcelain"],
            stderr=subprocess.DEVNULL, text=True
        ).strip()
        git_info = branch + ("*" if status else "")
    except Exception:
        pass

# Session/weekly usage, as reported by Claude Code. Idle chats keep sending old numbers, so an older reading never replaces a newer one.
path = os.path.expanduser("~/.claude_usage.json")
now  = datetime.datetime.now(datetime.timezone.utc)
try:
    with open(path) as f:
        saved = json.load(f)
    saved["sessionPct"]
except Exception:
    saved = {}
limits, fresh = cc.get("rate_limits") or {}, dict(saved)
for name, key in (("session", "five_hour"), ("weekly", "seven_day")):
    x = limits.get(key) or {}
    pct, at = x.get("used_percentage"), x.get("resets_at")
    old = saved.get(name + "ResetAt") or 0
    if pct is None or not at or at < old - 120 or (at <= old + 120 and pct < (saved.get(name + "Pct") or 0)):
        continue
    fresh.update({name + "Pct": round(pct), name + "ResetAt": at, "scrapedAt": now.isoformat()})
if fresh != saved:
    try:
        with open(f"{path}.{os.getpid()}", "w") as f:
            json.dump(fresh, f)
        os.replace(f"{path}.{os.getpid()}", path)
    except OSError:
        pass

def live(name):
    at = fresh.get(name + "ResetAt")
    return 0 if at and at < now.timestamp() else fresh.get(name + "Pct", "?")
s, w, scraped = live("session"), live("weekly"), fresh.get("scrapedAt", "")

age_str = "·now"
if scraped:
    try:
        dt  = datetime.datetime.fromisoformat(scraped.replace("Z", "+00:00"))
        age = int((datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds() // 60)
        age_str = f"·{age}m" if age > 0 else "·now"
    except Exception:
        pass

orange = "\033[38;5;166m"
white  = "\033[97m"
green  = "\033[92m"
yellow = "\033[93m"
red    = "\033[91m"
cyan   = "\033[96m"
dim    = "\033[2m"
reset  = "\033[0m"

# Context bar (8 chars) colored green/yellow/red by threshold
if ctx_pct is None:
    ctx_color = white
    ctx_str   = "?%"
    bar       = "·" * 8
elif ctx_pct < 50:
    ctx_color = green
    ctx_str   = f"{ctx_pct:.0f}%"
elif ctx_pct < 80:
    ctx_color = yellow
    ctx_str   = f"{ctx_pct:.0f}%"
else:
    ctx_color = red
    ctx_str   = f"{ctx_pct:.0f}%"

if ctx_pct is not None:
    filled = round(ctx_pct / 100 * 8)
    bar    = "█" * filled + "░" * (8 - filled)

# Session token count (input + output cumulative for this session)
session_tokens = None
if input_tokens is not None and output_tokens is not None:
    session_tokens = input_tokens + output_tokens
elif ctx_pct is not None and ctx_total is not None:
    # Fallback: estimate from context window occupancy
    session_tokens = int(ctx_pct / 100 * ctx_total)

def fmt_tokens(n):
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    if n >= 1000:
        return f"{n/1000:.1f}k"
    return str(n)

parts = [f"{orange}S:{s}%{reset} {white}W:{w}% {age_str}{reset}"]
if model:
    parts.append(f"{cyan}{model}{reset}")
parts.append(f"{ctx_color}[{bar}] {ctx_str}{reset}")
if session_tokens is not None:
    parts.append(f"{white}{fmt_tokens(session_tokens)} tok{reset}")
if cost is not None:
    parts.append(f"{dim}${cost:.4f}{reset}")
if git_info:
    parts.append(f"{dim}{git_info}{reset}")

print("  ".join(parts), end="")
EOF
