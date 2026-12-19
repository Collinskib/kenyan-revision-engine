#!/usr/bin/env python3
"""
Watch LXTerminal windows for failed interactive Devin CLI sessions and resume them.

Requires X11, wmctrl, python3-pyatspi, and python3-xlib. The script reads terminal
contents through AT-SPI accessibility APIs, checks network reachability, selects the
failed tab with LXTerminal's keyboard shortcuts, and sends synthetic key events
directly to that window without changing the user's focused window.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

try:
    import pyatspi
except ImportError:  # pragma: no cover - depends on host packages
    pyatspi = None

try:
    from Xlib import X, XK, display
    from Xlib.protocol import event as xevent
except ImportError:  # pragma: no cover - depends on host packages
    X = XK = display = xevent = None


DEVIN_MARKERS = (
    "guide devin while it works",
    "ask devin to build features",
    "devin finished",
    "swe-",
    "ctrl+o",
)

# These strings appear together in Devin's terminal error card. Requiring the
# warning-triangle layout or companion text prevents matching user/chat text
# that merely discusses the error.
ERROR_COMPANIONS = (
    "an unexpected error occurred",
    "devin encountered an error",
    "agent error",
    "failed to send message",
    "connection error, send a message to continue",
)

PRIMARY_ERROR_PHRASES = (
    "something went wrong",
    "an unexpected error occurred",
    "devin encountered an error",
)

ACTIVE_AFTER_MARKERS = (
    "esc twice to interrupt",
    "connection failed (attempt",
    "retrying…",
    "retrying...",
    "thinking ·",
    "running tools",
)

SHIFTED_CHARS = '~!@#$%^&*()_+{}|:"<>?'


@dataclass
class TerminalTarget:
    pid: int
    app_index: int
    frame_index: int
    tab_index: int
    window_title: str
    tab_title: str
    frame: object
    tab: object
    terminal: object
    text: str

    @property
    def key(self) -> str:
        return f"{self.pid}:{self.frame_index}:{self.tab_index}:{self.tab_title}"

    @property
    def label(self) -> str:
        tab = self.tab_title.strip() or f"tab {self.tab_index + 1}"
        return f"pid {self.pid}, {tab!r}"


@dataclass
class Detection:
    action: str  # "go_on" or "press_enter"
    reason: str
    fingerprint: str


def safe_role(obj) -> str:
    try:
        return obj.getRoleName()
    except Exception:
        return ""


def safe_name(obj) -> str:
    try:
        return obj.name or ""
    except Exception:
        return ""


def children(obj):
    try:
        count = obj.childCount
    except Exception:
        return
    for index in range(count):
        try:
            child = obj.getChildAtIndex(index)
        except Exception:
            child = None
        if child is not None:
            yield child


def collect_role(obj, wanted_role: str, out: list) -> None:
    if safe_role(obj) == wanted_role:
        out.append(obj)
    for child in children(obj):
        collect_role(child, wanted_role, out)


def first_role(obj, wanted_role: str):
    found = []
    collect_role(obj, wanted_role, found)
    return found[0] if found else None


def terminal_text(terminal) -> str:
    try:
        text_iface = terminal.queryText()
        count = text_iface.characterCount
        return text_iface.getText(0, count) if count else ""
    except Exception:
        return ""


def scan_lxterminals() -> list[TerminalTarget]:
    if pyatspi is None:
        raise RuntimeError("python3-pyatspi is not installed")

    targets: list[TerminalTarget] = []
    desktop = pyatspi.Registry.getDesktop(0)
    for app_index in range(desktop.childCount):
        try:
            app = desktop.getChildAtIndex(app_index)
        except Exception:
            continue
        if app is None or safe_name(app).lower() != "lxterminal":
            continue
        try:
            pid = app.get_process_id()
        except Exception:
            continue

        frames = []
        collect_role(app, "frame", frames)
        for frame_index, frame in enumerate(frames):
            window_title = safe_name(frame)
            tabs = []
            collect_role(frame, "page tab", tabs)
            for tab_index, tab in enumerate(tabs):
                terminal = first_role(tab, "terminal")
                if terminal is None:
                    continue
                targets.append(
                    TerminalTarget(
                        pid=pid,
                        app_index=app_index,
                        frame_index=frame_index,
                        tab_index=tab_index,
                        window_title=window_title,
                        tab_title=safe_name(tab),
                        frame=frame,
                        tab=tab,
                        terminal=terminal,
                        text=terminal_text(terminal),
                    )
                )
    return targets


def looks_like_devin(text: str, tab_title: str, window_title: str) -> bool:
    title = f"{tab_title} {window_title}".lower().lstrip("* ")
    if title.startswith("devin") or "devin:" in title:
        return True
    lower = text.lower()
    return any(marker in lower for marker in DEVIN_MARKERS)


def has_active_work_after(text_after_error: str) -> bool:
    return any(marker in text_after_error for marker in ACTIVE_AFTER_MARKERS)


def compact_fingerprint(text: str) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    return hashlib.sha256(compact.encode("utf-8", "replace")).hexdigest()[:16]


def detect_failure(text: str, tab_title: str, window_title: str, loose: bool = False) -> Optional[Detection]:
    """Classify the current visible terminal text without matching ordinary chat mentions."""
    if not text or not looks_like_devin(text, tab_title, window_title):
        return None

    tail = text[-3200:]
    lower = tail.lower()

    reconnect_pos = lower.rfind("agent connection lost")
    if reconnect_pos >= 0:
        reconnect_context = lower[reconnect_pos : reconnect_pos + 500]
        if "press enter to reconnect" in reconnect_context:
            after = lower[reconnect_pos + len("agent connection lost") :]
            if not has_active_work_after(after):
                return Detection(
                    action="press_enter",
                    reason="explicit reconnect prompt",
                    fingerprint=compact_fingerprint(lower[reconnect_pos : reconnect_pos + 700]),
                )

    best_pos = -1
    best_phrase = ""
    for phrase in PRIMARY_ERROR_PHRASES:
        pos = lower.rfind(phrase)
        if pos > best_pos:
            best_pos = pos
            best_phrase = phrase

    if best_pos < 0:
        return None

    # The input/status chrome remains below the error card. If the phrase is far
    # above the visible tail, it is probably scrollback or quoted chat content.
    if len(lower) - best_pos > 1900:
        return None

    after = lower[best_pos + len(best_phrase) :]
    if has_active_work_after(after):
        return None

    context = lower[max(0, best_pos - 550) : best_pos + 750]
    companion = next((item for item in ERROR_COMPANIONS if item in context), None)

    # Devin's real failure card is rendered as its own warning line:
    #   ▲ Something went wrong
    # Chat/transcript text normally mentions the words inline without that
    # triangle-prefixed line layout, so this is a high-confidence discriminator.
    line_start = lower.rfind("\n", 0, best_pos) + 1
    line_prefix = lower[line_start:best_pos]
    icon_matched = bool(re.fullmatch(r"\s*▲\s*", line_prefix))

    if best_phrase in ("an unexpected error occurred", "devin encountered an error"):
        matched = True
    elif best_phrase == "something went wrong":
        matched = icon_matched or bool(companion) or loose
    else:
        matched = False

    if not matched:
        return None

    if icon_matched:
        evidence = "warning-card icon"
    elif companion:
        evidence = repr(companion)
    else:
        evidence = "loose match"

    return Detection(
        action="go_on",
        reason=f"{best_phrase!r} with {evidence}",
        fingerprint=compact_fingerprint(f"go_on|{best_phrase}|{companion or ''}|{icon_matched}"),
    )


def injected_message_visible_after_failure(text: str, message: str) -> bool:
    if not text or not message.strip():
        return False
    lower = text.lower()
    error_positions = [lower.rfind(phrase) for phrase in PRIMARY_ERROR_PHRASES]
    error_pos = max(error_positions)
    if error_pos < 0:
        return False
    return lower.rfind(message.strip().lower()) > error_pos


def parse_host_port(value: str) -> tuple[str, int]:
    if ":" not in value:
        return value, 443
    host, port = value.rsplit(":", 1)
    return host.strip("[]"), int(port)


def tcp_reachable(host: str, port: int, timeout: float) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def network_reachable(checks: list[str], timeout: float) -> bool:
    for item in checks:
        try:
            host, port = parse_host_port(item)
        except ValueError:
            return False
        if not tcp_reachable(host, port, timeout):
            return False
    return True


def wmctrl_windows_by_pid(pid: int) -> list[str]:
    try:
        output = subprocess.check_output(["wmctrl", "-lp"], text=True, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        return []
    windows = []
    for line in output.splitlines():
        parts = line.split(None, 4)
        if len(parts) >= 3:
            try:
                line_pid = int(parts[2])
            except ValueError:
                continue
            if line_pid == pid:
                windows.append(parts[0])
    return windows


class X11Input:
    """Keyboard input sent directly to the target window with XSendEvent."""

    def __init__(self, target_window_id: str):
        if display is None or xevent is None:
            raise RuntimeError("python3-xlib is not installed")
        self.display = display.Display()
        self.root = self.display.screen().root
        self.window = self.display.create_resource_object("window", int(target_window_id, 16))
        self.shift_keycode = self.display.keysym_to_keycode(XK.string_to_keysym("Shift_L"))

    def _key_event(self, keycode: int, event_class, state: int = 0) -> None:
        key_event = event_class(
            time=X.CurrentTime,
            root=self.root,
            window=self.window,
            same_screen=1,
            child=X.NONE,
            root_x=0,
            root_y=0,
            event_x=0,
            event_y=0,
            state=state,
            detail=keycode,
        )
        self.window.send_event(key_event, propagate=True)
        self.display.sync()

    def tap_keysym(self, keysym: int, shift: bool = False, delay: float = 0.018) -> None:
        keycode = self.display.keysym_to_keycode(keysym)
        if not keycode:
            raise RuntimeError(f"no keycode for keysym {keysym}")
        state = X.ShiftMask if shift else 0
        if shift:
            self._key_event(self.shift_keycode, xevent.KeyPress, 0)
            time.sleep(delay)
        self._key_event(keycode, xevent.KeyPress, state)
        time.sleep(delay)
        self._key_event(keycode, xevent.KeyRelease, state)
        if shift:
            time.sleep(delay)
            self._key_event(self.shift_keycode, xevent.KeyRelease, X.ShiftMask)
        time.sleep(delay)

    def press_enter(self) -> None:
        self.tap_keysym(XK.string_to_keysym("Return"), delay=0.025)

    def press_ctrl_page(self, direction: str) -> None:
        keysym_name = "Next" if direction == "down" else "Prior"
        control_keycode = self.display.keysym_to_keycode(XK.string_to_keysym("Control_L"))
        page_keycode = self.display.keysym_to_keycode(XK.string_to_keysym(keysym_name))
        self._key_event(control_keycode, xevent.KeyPress, 0)
        time.sleep(0.018)
        self._key_event(page_keycode, xevent.KeyPress, X.ControlMask)
        time.sleep(0.018)
        self._key_event(page_keycode, xevent.KeyRelease, X.ControlMask)
        time.sleep(0.018)
        self._key_event(control_keycode, xevent.KeyRelease, X.ControlMask)
        time.sleep(0.03)

    def type_text(self, text: str) -> None:
        for char in text:
            if char == "\n":
                self.press_enter()
                continue
            if not char.isascii() or not char.isprintable():
                raise RuntimeError(f"cannot type non-ASCII/control character {char!r}")
            keysym = ord(char)
            shift = char.isupper() or char in SHIFTED_CHARS
            self.tap_keysym(keysym, shift=shift)


def terminal_is_active(terminal) -> bool:
    try:
        x, y, width, height = terminal.queryComponent().getExtents(0)
    except Exception:
        return False
    # LXTerminal/AT-SPI reports inactive notebook pages at x/y = -2147483648.
    return width > 20 and height > 20 and x > -1000000 and y > -1000000


def frame_targets(pid: int, frame_index: int) -> list[TerminalTarget]:
    return sorted(
        [item for item in scan_lxterminals() if item.pid == pid and item.frame_index == frame_index],
        key=lambda item: item.tab_index,
    )


def select_lxterminal_tab(pid: int, frame_index: int, tab_index: int, keyboard: X11Input) -> bool:
    """Select a tab using LXTerminal's Ctrl+PageUp/PageDown shortcuts.

    Returns True only after AT-SPI confirms the requested terminal is the active
    notebook page. The caller must not type unless this returns True.
    """
    siblings = frame_targets(pid, frame_index)
    target = next((item for item in siblings if item.tab_index == tab_index), None)
    if target is None:
        return False
    if terminal_is_active(target.terminal):
        return True

    active = next((item for item in siblings if terminal_is_active(item.terminal)), None)
    if active is None:
        return False

    delta = tab_index - active.tab_index
    direction = "down" if delta > 0 else "up"
    for _ in range(abs(delta)):
        keyboard.press_ctrl_page(direction)
        time.sleep(0.22)
        siblings = frame_targets(pid, frame_index)
        target = next((item for item in siblings if item.tab_index == tab_index), None)
        if target is not None and terminal_is_active(target.terminal):
            return True
    return False


def send_resume_input(
    target: TerminalTarget,
    detection: Detection,
    message: str,
    restore_tab: bool = True,
) -> None:
    windows = wmctrl_windows_by_pid(target.pid)
    if not windows:
        raise RuntimeError(f"no X11 window found for LXTerminal pid {target.pid}")

    window_id = windows[0]
    keyboard = X11Input(window_id)
    previous_tab_index = None

    if not terminal_is_active(target.terminal):
        siblings = frame_targets(target.pid, target.frame_index)
        active = next((item for item in siblings if terminal_is_active(item.terminal)), None)
        if active is None:
            raise RuntimeError("no active terminal tab found in the target LXTerminal window")
        previous_tab_index = active.tab_index

    # Keyboard input is sent to the window's currently selected terminal.
    # Therefore the target tab must first be selected and verified; otherwise
    # typing could land in the wrong Devin session.
    if not select_lxterminal_tab(target.pid, target.frame_index, target.tab_index, keyboard):
        raise RuntimeError("target terminal did not become active; refusing to type")

    if detection.action == "press_enter":
        keyboard.press_enter()
    else:
        keyboard.type_text(message)
        keyboard.press_enter()

    time.sleep(0.35)
    if restore_tab and previous_tab_index is not None and previous_tab_index != target.tab_index:
        try:
            select_lxterminal_tab(target.pid, target.frame_index, previous_tab_index, keyboard)
        except Exception:
            pass


def log_line(log_file: Optional[str], message: str) -> None:
    line = f"{datetime.now().isoformat(timespec='seconds')} {message}"
    print(line, flush=True)
    if log_file:
        os.makedirs(os.path.dirname(os.path.expanduser(log_file)), exist_ok=True)
        with open(os.path.expanduser(log_file), "a", encoding="utf-8") as handle:
            handle.write(line + "\n")


def scan_report(loose: bool = False) -> int:
    try:
        targets = scan_lxterminals()
    except Exception as exc:
        print(f"scan failed: {exc}", file=sys.stderr)
        return 2
    if not targets:
        print("No LXTerminal terminal tabs found.")
        return 0
    for target in targets:
        detection = detect_failure(target.text, target.tab_title, target.window_title, loose=loose)
        state = f"{detection.action}: {detection.reason}" if detection else "no actionable failure"
        devin = "devin" if looks_like_devin(target.text, target.tab_title, target.window_title) else "not-devin"
        print(f"{target.label} [{devin}] {state}")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Auto-resume failed interactive Devin CLI sessions running in LXTerminal."
    )
    parser.add_argument("--interval", type=float, default=3.0, help="poll interval in seconds (default: 3)")
    parser.add_argument("--cooldown", type=float, default=180.0, help="seconds before retrying the same error (default: 180)")
    parser.add_argument("--message", default="go on", help="message typed for a failed session (default: 'go on')")
    parser.add_argument("--network-check", action="append", default=None,
                        help="host:port that must accept TCP connections; repeatable (default: server.self-serve.windsurf.com:443)")
    parser.add_argument("--network-timeout", type=float, default=2.5, help="TCP connect timeout in seconds (default: 2.5)")
    parser.add_argument("--network-stable-for", type=float, default=5.0,
                        help="network must stay reachable this long before input is sent (default: 5)")
    parser.add_argument("--dry-run", action="store_true", help="detect and log only; never click or type")
    parser.add_argument("--scan", action="store_true", help="scan once, print statuses, and exit")
    parser.add_argument("--loose", action="store_true",
                        help="accept a bare 'Something went wrong' near the prompt (less safe; strict matching is default)")
    parser.add_argument("--no-restore-tab", action="store_true", help="leave the resumed tab selected instead of returning to the previously selected tab")
    parser.add_argument("--log-file", default=os.path.expanduser("~/.cache/devin-session-watchdog.log"),
                        help="append actions to this file (default: ~/.cache/devin-session-watchdog.log)")
    args = parser.parse_args(argv)

    if args.scan:
        return scan_report(loose=args.loose)

    if os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland":
        print("This watchdog requires X11; Wayland does not support this wmctrl/XSendEvent workflow.", file=sys.stderr)
        return 2
    if pyatspi is None:
        print("Missing pyatspi. Install python3-pyatspi / python3-pyatspi2.", file=sys.stderr)
        return 2
    if display is None:
        print("Missing python3-xlib.", file=sys.stderr)
        return 2

    checks = args.network_check or ["server.self-serve.windsurf.com:443"]
    attempts: dict[str, tuple[str, float]] = {}
    first_network_success: Optional[float] = None

    log_line(args.log_file, f"watchdog started; checks={checks} dry_run={args.dry_run}")

    while True:
        now = time.monotonic()
        try:
            targets = scan_lxterminals()
        except Exception as exc:
            log_line(args.log_file, f"scan error: {exc}")
            targets = []

        pending: list[tuple[TerminalTarget, Detection]] = []
        for target in targets:
            detection = detect_failure(target.text, target.tab_title, target.window_title, loose=args.loose)
            if detection is None:
                attempts.pop(target.key, None)
                continue
            if detection.action == "go_on" and injected_message_visible_after_failure(target.text, args.message):
                attempts.pop(target.key, None)
                continue
            last = attempts.get(target.key)
            if last and last[0] == detection.fingerprint and now - last[1] < args.cooldown:
                continue
            pending.append((target, detection))

        # Only probe the network when there is something worth resuming. This
        # avoids making a TCP connection every few seconds while all sessions
        # are healthy.
        if pending:
            net_ok = network_reachable(checks, args.network_timeout)
            network_now = time.monotonic()
            if net_ok:
                if first_network_success is None:
                    first_network_success = network_now
            else:
                first_network_success = None
            network_stable = net_ok and first_network_success is not None and network_now - first_network_success >= args.network_stable_for
        else:
            first_network_success = None
            network_stable = False

        for target, detection in pending:
            if not network_stable:
                # Do not log every poll while the network is down.
                continue

            if args.dry_run:
                log_line(args.log_file, f"DRY RUN would send {detection.action} to {target.label}: {detection.reason}")
                attempts[target.key] = (detection.fingerprint, now)
                continue

            try:
                send_resume_input(
                    target,
                    detection,
                    args.message,
                    restore_tab=not args.no_restore_tab,
                )
                attempts[target.key] = (detection.fingerprint, now)
                if detection.action == "press_enter":
                    action_text = "pressed Enter"
                else:
                    action_text = f"typed {args.message!r} and pressed Enter"
                log_line(args.log_file, f"{action_text} in {target.label}: {detection.reason}")
            except Exception as exc:
                attempts[target.key] = (detection.fingerprint, now)
                log_line(args.log_file, f"failed to resume {target.label}: {exc}")

        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
