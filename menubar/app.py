#!/usr/bin/env python3
"""ClaudeWatch — macOS menu bar app, minimal mono."""

import json
import os
import time
from datetime import datetime

import rumps

DATA_FILE     = os.path.expanduser("~/.claude_usage.json")  # written by statusline.sh
# Written by the Claude desktop app while its menu bar icon is on. Not documented, so it is only a second source.
APP_FILE      = os.path.expanduser("~/Library/Application Support/Claude/plan-usage-history.json")
HISTORY_FILE  = os.path.expanduser("~/.claude_usage_history.json")
SETTINGS_FILE = os.path.expanduser("~/.claude_watch_settings.json")
MAX_HISTORY   = 200
SPARK_CHARS   = "▁▂▃▄▅▆▇█"

# ---------------------------------------------------------------------------
# Colours — mono only
#   c_pri  : session filled dots + sparkline + title S:%
#   c_sec  : weekly  filled dots + sparkline + title W:%
#   c_unf  : empty dots
#   c_sep  : │ separators
# ---------------------------------------------------------------------------

try:
    from AppKit import (
        NSAttributedString, NSMutableAttributedString,
        NSForegroundColorAttributeName, NSColor,
    )
    from Foundation import NSMakeRange
    _HAS_APPKIT = True

    # Adaptive system colors — pure white in dark mode, pure black in light mode
    C_PRI = NSColor.labelColor()              # filled blocks (used)
    C_SEC = NSColor.labelColor()              # weekly filled (same)
    C_UNF = NSColor.tertiaryLabelColor()      # unfilled blocks (remaining)
    C_SEP = NSColor.quaternaryLabelColor()    # │ separators

except ImportError:
    _HAS_APPKIT = False
    C_PRI = C_SEC = C_UNF = C_SEP = None


def _set_segments(target, segments: list) -> None:
    """Apply [(text, NSColor|None), …] to a MenuItem or App (status bar)."""
    full = "".join(t for t, _ in segments)
    if not _HAS_APPKIT:
        if isinstance(target, rumps.App): target.title = full
        else: target.title = full
        return
    try:
        astr = NSMutableAttributedString.alloc().initWithString_(full)
        pos  = 0
        for text, color in segments:
            if color is not None:
                astr.addAttribute_value_range_(
                    NSForegroundColorAttributeName, color, NSMakeRange(pos, len(text))
                )
            pos += len(text)
        if isinstance(target, rumps.App):
            target._status_item.button().setAttributedTitle_(astr)
        else:
            target._menuitem.setAttributedTitle_(astr)
    except Exception:
        if isinstance(target, rumps.App): target.title = full
        else: target.title = full


def _bar_segs(pct: int, c_filled, c_unfilled, c_sep, n: int = 8):
    """Solid-block progress bar: █ white filled, ▒ grey unfilled, │ separators."""
    filled = round(pct / 100 * n)
    segs   = []
    for i in range(n):
        if i > 0:
            segs.append(("│", c_sep))
        segs.append(("█" if i < filled else "▒",
                      c_filled if i < filled else c_unfilled))
    return segs


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

def _load_settings() -> dict:
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE) as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {"showGraph": True}


def _save_settings(s: dict) -> None:
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(s, f, indent=2)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Reading the numbers (local files only)
# ---------------------------------------------------------------------------

def _load_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (ValueError, OSError):
        return None


def _seen(usage) -> float:
    try:
        return datetime.fromisoformat(usage["scrapedAt"].replace("Z", "+00:00")).timestamp()
    except (KeyError, TypeError, ValueError, AttributeError):
        return 0


def _get_usage() -> dict:
    """The newest of the two sources. A window whose reset time has passed counts as 0%."""
    u = _load_json(DATA_FILE)
    u = dict(u) if isinstance(u, dict) else {}
    try:
        last = max(_load_json(APP_FILE)["samples"], key=lambda x: x["t"])
        if last["t"] / 1000 > _seen(u):
            u.update(sessionPct=round(last["u"]["fh"]), weeklyPct=round(last["u"]["sd"]),
                     scrapedAt=datetime.fromtimestamp(last["t"] / 1000).astimezone().isoformat())
    except (TypeError, KeyError, ValueError):
        pass
    for name in ("session", "weekly"):
        at = u.get(name + "ResetAt")
        if at and at < time.time():
            u[name + "ResetAt"] = None
            if _seen(u) < at:
                u[name + "Pct"] = 0
    return u


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------

def _append_history(data: dict) -> None:
    """One entry per new reading, at most every 3 minutes."""
    if data.get("sessionPct") is None and data.get("weeklyPct") is None:
        return
    last = (_get_history() or [{}])[-1]
    if _seen(data) - _seen({"scrapedAt": last.get("ts")}) < 180:
        return
    entry = {"s": data.get("sessionPct"), "w": data.get("weeklyPct"), "ts": data.get("scrapedAt")}
    try:
        history = []
        if os.path.exists(HISTORY_FILE):
            with open(HISTORY_FILE) as f:
                history = json.load(f)
        history.append(entry)
        with open(HISTORY_FILE, "w") as f:
            json.dump(history[-MAX_HISTORY:], f)
    except (json.JSONDecodeError, OSError):
        pass


def _get_history() -> list:
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE) as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return []


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

def _sparkline(values: list, width: int = 14) -> str:
    vals = [v for v in values if v is not None]
    if not vals:
        return ""
    vals = vals[-width:]
    lo, hi = min(vals), max(vals)
    if lo == hi:
        return "▄" * len(vals)
    return "".join(
        SPARK_CHARS[round((v - lo) / (hi - lo) * (len(SPARK_CHARS) - 1))]
        for v in vals
    )


def _trend_label(values: list) -> str:
    vals = [v for v in values if v is not None]
    if len(vals) < 3:
        return "gathering data…"
    diff = vals[-1] - vals[max(0, len(vals) - 20)]
    if diff < -30: return "↺ reset"
    if diff > 2:   return f"↑ +{diff}%"
    if diff < -2:  return f"↓ {diff}%"
    return "→ steady"


def _fmt_reset(at):
    if not at:
        return None
    left = round((at - time.time()) / 60)
    if left < 24 * 60:
        return f"in {left // 60} h {left % 60} min" if left >= 60 else f"in {left} min"
    return datetime.fromtimestamp(at).strftime("%a %H:%M")


def _fmt_time(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone().strftime("%b %d %H:%M")
    except ValueError:
        return iso


# ---------------------------------------------------------------------------
# Menu bar app
# ---------------------------------------------------------------------------

class ClaudeWatchApp(rumps.App):
    def __init__(self):
        super().__init__("Claude", quit_button=None)

        self._settings = _load_settings()

        _noop = lambda _: None

        self._item_session_pct   = rumps.MenuItem("Session:  —",          callback=_noop)
        self._item_session_reset = rumps.MenuItem("  ↺ resets  —",        callback=_noop)
        self._item_session_graph = rumps.MenuItem("  session history",     callback=_noop)
        self._item_weekly_pct    = rumps.MenuItem("Weekly:   —",           callback=_noop)
        self._item_weekly_reset  = rumps.MenuItem("  ↺ weekly resets  —",  callback=_noop)
        self._item_weekly_graph  = rumps.MenuItem("  weekly history",      callback=_noop)
        self._item_updated       = rumps.MenuItem("Last updated:  —",      callback=_noop)
        self._item_toggle_graph  = rumps.MenuItem("Graph  ✓",              callback=self._toggle_graph)

        self.menu = [
            self._item_session_pct,
            self._item_session_reset,
            self._item_session_graph,
            None,
            self._item_weekly_pct,
            self._item_weekly_reset,
            self._item_weekly_graph,
            None,
            self._item_updated,
            None,
            self._item_toggle_graph,
            rumps.MenuItem("Open usage page", callback=self._open_settings),
            rumps.MenuItem("Quit",          callback=self._quit),
        ]

        self._apply_graph_visibility()

        self._timer = rumps.Timer(self._refresh_ui, 30)
        self._timer.start()
        self._refresh_ui(None)

    def _refresh_ui(self, _sender) -> None:
        u       = _get_usage()
        _append_history(u)
        s_pct   = u.get("sessionPct")
        s_reset = _fmt_reset(u.get("sessionResetAt"))
        w_pct   = u.get("weeklyPct")
        w_reset = _fmt_reset(u.get("weeklyResetAt"))
        scraped = u.get("scrapedAt")

        history = _get_history()
        s_vals  = [h.get("s") for h in history]
        w_vals  = [h.get("w") for h in history]

        # --- Status bar ---
        parts = []
        if s_pct is not None: parts.append(f"S:{s_pct}%")
        if w_pct is not None: parts.append(f"W:{w_pct}%")
        title = "  ".join(parts) if parts else "—"
        _set_segments(self, [(title, C_PRI)])

        # --- Session bar ---
        if s_pct is not None:
            _set_segments(self._item_session_pct,
                [("Session:  ", None)]
                + _bar_segs(s_pct, C_PRI, C_UNF, C_SEP)
                + [(f"  {s_pct}%", C_PRI)]
            )
        else:
            _set_segments(self._item_session_pct, [("Session:  —", None)])

        _set_segments(self._item_session_reset, [
            (f"  ↺ resets  {s_reset}" if s_reset else "  ↺ resets  —", None)
        ])

        spark_s = _sparkline(s_vals)
        _set_segments(self._item_session_graph,
            [("  ", None), (spark_s, C_PRI), (f"  {_trend_label(s_vals)}", None)]
            if spark_s else [("  no history yet", None)]
        )

        # --- Weekly bar ---
        if w_pct is not None:
            _set_segments(self._item_weekly_pct,
                [("Weekly:   ", None)]
                + _bar_segs(w_pct, C_SEC, C_UNF, C_SEP)
                + [(f"  {w_pct}%", C_SEC)]
            )
        else:
            _set_segments(self._item_weekly_pct, [("Weekly:   —", None)])

        _set_segments(self._item_weekly_reset, [
            (f"  ↺ resets  {w_reset}" if w_reset else "  ↺ resets  —", None)
        ])

        spark_w = _sparkline(w_vals)
        _set_segments(self._item_weekly_graph,
            [("  ", None), (spark_w, C_SEC), (f"  {_trend_label(w_vals)}", None)]
            if spark_w else [("  no history yet", None)]
        )

        # --- Last updated ---
        _set_segments(self._item_updated, [
            (f"Last updated:  {_fmt_time(scraped)}" if scraped else "Last updated:  —", None)
        ])

    def _toggle_graph(self, _sender):
        self._settings["showGraph"] = not self._settings.get("showGraph", True)
        _save_settings(self._settings)
        self._apply_graph_visibility()
        self._refresh_ui(None)

    def _apply_graph_visibility(self):
        show = self._settings.get("showGraph", True)
        self._item_toggle_graph.title = "Graph  ✓" if show else "Graph"
        if _HAS_APPKIT:
            self._item_session_graph._menuitem.setHidden_(not show)
            self._item_weekly_graph._menuitem.setHidden_(not show)

    def _open_settings(self, _sender):
        import subprocess
        subprocess.Popen(["open", "https://claude.ai/settings/usage"])

    def _quit(self, _sender):
        import subprocess
        plist = os.path.expanduser("~/Library/LaunchAgents/com.claudetracker.menubar.plist")
        subprocess.call(["launchctl", "unload", plist])
        rumps.quit_application()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    ClaudeWatchApp().run()
