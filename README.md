# ClaudeWatch

A minimal macOS menu bar app that shows your Claude session and weekly usage without a browser. It reads two local files and nothing else.

![Demo](Demo.gif)

```
Claude S:71%  W:14%
  ┌─────────────────────────────────┐
  │ Session:  █│█│█│█│█│▒│▒│▒  71% │
  │   ↺ resets  in 6 min           │
  │   ▁▂▃▄▅▆▇▇██  ↑ +15%          │
  │                                 │
  │ Weekly:   █│▒│▒│▒│▒│▒│▒│▒  14% │
  │   ↺ resets  Thu 12:00 AM       │
  │   ▁▁▁▁▂▂▂▂▃▃  → steady        │
  │                                 │
  │ Last updated:  Apr 30 14:22    │
  │                                 │
  │ Open Settings                  │
  │ Quit                           │
  └─────────────────────────────────┘
```

**S** = current session · **W** = weekly across all models

---

## Installation

```bash
git clone https://github.com/Alex-duh/claude-usage-tracker.git
cd claude-usage-tracker
```

---

## How it works

Everything stays on your Mac. ClaudeWatch opens no web page and makes no network request.

```
Claude Code ──▶ statusline.sh ──▶ ~/.claude_usage.json ──┐
                                                          ├──▶ menu bar (the newest reading wins)
Claude desktop app ──▶ plan-usage-history.json ───────────┘
```

- **Claude Code** gives its status line your official [plan limits and reset times](https://code.claude.com/docs/en/statusline).
  `statusline.sh` shows them and saves them.
- **The Claude desktop app** also writes your limits to a local file while its menu bar icon is on. That file has no reset times and is
  not documented, so it is only the second source and may stop working after an update.

Earlier versions used a Chrome extension that opened the usage page every 3 minutes. **If you installed it, remove it in
`chrome://extensions`**, or it keeps opening tabs. The old code is in `_archive/chrome-extension/`.

---

## Features

### Live progress bars
Both session and weekly usage shown as solid block bars — white filled, grey remaining — that adapt automatically to light and dark mode.

### Sparkline history graphs
Readings are saved locally, at most one every 3 minutes. The dropdown shows a mini graph of the last 14 readings so you can see usage trajectory at a glance. Toggle it on or off with the **Graph** button in the menu.

```
▁▂▃▄▅▆▇▇██  ↑ +15%
```

### Trend indicators
Compares current usage to ~1 hour ago and shows whether you're accelerating, steady, or if a session reset was detected.

| Indicator | Meaning |
|---|---|
| `↑ +15%` | Used 15% more than an hour ago |
| `→ steady` | Usage rate is flat |
| `↓ -5%` | Less usage than an hour ago |
| `↺ reset` | Session reset detected |

### Claude Code statusline
Usage is shown directly in the Claude Code terminal UI — a single color-coded line with everything you need at a glance.

![Terminal](terminal.png)

```
◆ Claude  S:71% W:14% ·2m  claude-sonnet-4-6  [███░░░░░] 42%  $0.0312  main*
```

| Segment | Color | Source |
|---|---|---|
| `S:71%` session / `W:14%` weekly | Anthropic orange / white | Claude Code (stdin JSON) |
| `·2m` data age | white | time since the numbers last changed |
| `claude-sonnet-4-6` model name | cyan | Claude Code (stdin JSON) |
| `[███░░░░░] 42%` context bar | green <50% · yellow <80% · red ≥80% | Claude Code (stdin JSON) |
| `$0.0312` session cost | white | Claude Code (stdin JSON) |
| `main*` git branch (`*` = dirty) | dim | `git status` in current workspace |

### No credentials
ClaudeWatch never reads session keys, API tokens or cookies.

### Persists across restarts
Last known values are restored immediately on launch from `~/.claude_usage.json`, so the menu bar shows your last known numbers right away.

---

## Requirements

- macOS 12 or later
- Python 3.9 or later (`python3 --version` to check)
- Claude Code with a Pro, Max or Ultra plan

---

## Setup

### Part 1 — Menu bar app (one-time install)

Installs the app as a **login item** — starts automatically at every login, no terminal needed after this.

```bash
cd menubar
bash install.sh
```

`Claude —` appears in your menu bar within a few seconds. After the next reboot it starts on its own.

> **To stop:** Click **Quit** in the menu bar dropdown.
>
> **To reopen after quitting:** just type `cw` in any terminal — the alias is installed automatically by `install.sh`.
>
> **Manual restart (if needed):**
> ```bash
> launchctl load ~/Library/LaunchAgents/com.claudetracker.menubar.plist
> ```

### Part 2 — Claude Code status line

Add this to `~/.claude/settings.json`, with the real path to this folder:

```json
{
  "statusLine": {
    "type": "command",
    "command": "bash /path/to/claude-usage-tracker/menubar/statusline.sh"
  }
}
```

Send Claude Code one message. The numbers appear after its first reply.

> Do not install this in a folder that iCloud syncs, such as Documents. iCloud can move the app's files off your Mac, and then it can't start.

---

## Comparison

|  | ClaudeWatch | ClaudeMeter | Claude-Usage-Tracker |
|---|---|---|---|
| Language | Python | Swift | Swift |
| macOS requirement | 12+ | 14+ (Sonoma) | 14+ (Sonoma) |
| Install | `bash install.sh` | Xcode or unsigned .dmg | Xcode or unsigned .dmg |
| Credential access | None | Extracts session key | Extracts session key + API key |
| ToS risk | None | Flagged in their own README | Sends anonymous analytics |
| Usage history + trends | ✓ | ✗ | ✗ |
| Claude Code statusline | ✓ | ✗ | ✓ |
| Adaptive dark / light mode | ✓ | ✓ | ✓ |

---

## Files

```
ClaudeWatch/
├── menubar/
│   ├── app.py                     # Menu bar app
│   ├── statusline.sh              # Claude Code status line; also saves the numbers
│   ├── requirements.txt           # rumps
│   ├── install.sh                 # One-time setup + login item registration
│   ├── start.sh                   # Manual launch for dev/testing
│   └── com.claudetracker.menubar.plist  # launchd config
│
├── _archive/chrome-extension/      # Old version, not used
├── .gitignore
└── README.md
```

---

## Troubleshooting

**Menu bar shows `—`**
→ Send a message in Claude Code, and check that the status line is set up (Part 2).

**The numbers look old**
→ They only change while Claude Code or the Claude desktop app is in use.

**Chrome keeps opening the usage page**
→ That is the old extension. Remove "Claude Usage Tracker" in `chrome://extensions`.

**Sparkline shows `no history yet`**
→ Normal on first launch. It fills in as you use Claude Code.

**Checking logs**
```bash
tail -f /tmp/claudetracker.log
tail -f /tmp/claudetracker.err
```

---

## License

MIT © 2025 Alex Du

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
