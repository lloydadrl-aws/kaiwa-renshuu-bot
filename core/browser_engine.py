"""Browser automation: launches your real Chrome, attaches Playwright to it via
CDP, sends messages into ICA's chat, and reads RIE's replies so they can be
spoken back via TTS.

Ported from nihongo-interpreter's proven browser_engine.py (broad selectors,
Enter-to-submit, presence-based reply detection), extended with reply-text
extraction since kaiwa practice needs to actually speak RIE's reply back --
nihongo-interpreter only needs to detect that a reply arrived, since a human
reads it directly on screen.
"""
import os
import re
import subprocess
import time

import requests

DEBUG_PORT_DEFAULT = 9222
DEFAULT_STARTUP_TIMEOUT = 15

# Confirmed via debug_selectors.py against ICA's real DOM structure.
# answer-bubble__text-message holds ONLY the reply text (no "Assistant 4:12 PM"
# prefix -- that's rendered separately in a sibling .answer-bubble__profile-bubble
# element). Deliberately NOT combined with .answer-bubble__text-bubble (its
# parent, containing the same text) -- selecting both would double-count every
# reply as 2 bubbles instead of 1, since one contains the other.
CHAT_BOX_SELECTOR = (
    "textarea, [placeholder*='type'], "
    "[placeholder*='message'], [contenteditable='true']"
)
BUBBLE_SELECTORS = ".answer-bubble__text-message"

# Matches lines that are just a speaker label + timestamp, e.g.:
#   "Assistant3:31 PM", "You 3:32 PM", "RIE 14:05", "3:31 PM" on its own
_UI_CHROME_LINE = re.compile(
    r"^\s*(you|assistant|rie)?\s*\d{1,2}:\d{2}\s*(am|pm)?\s*$",
    re.IGNORECASE,
)


def _clean_reply_text(raw_text: str) -> str:
    """Strips speaker-label/timestamp lines that some ICA layouts include
    inside the same element as the actual message text."""
    if not raw_text:
        return raw_text
    lines = raw_text.splitlines()
    cleaned_lines = [line for line in lines if not _UI_CHROME_LINE.match(line)]
    return "\n".join(cleaned_lines).strip()


# Kaiwa Renshuu Mode's session-end marker (Rie.md's "Session-End Output
# Sequence"). When present, only the text BEFORE this marker is a natural
# spoken closing line meant for TTS -- everything after it is the markdown/
# emoji-heavy Feedback Report, meant to be read on screen, never spoken.
SESSION_END_MARKER = "--以上--"


def split_speakable_reply(full_text: str) -> tuple[str, str]:
    """Splits a reply into (speakable_part, full_text_for_display).

    If SESSION_END_MARKER is present, speakable_part is just the natural
    closing line before it (the Feedback Report after it is excluded from
    TTS). If the marker isn't present, the whole reply is speakable as normal
    -- this only changes behavior for Kaiwa Renshuu's end-of-session turn.
    """
    if SESSION_END_MARKER in full_text:
        speakable = full_text.split(SESSION_END_MARKER, 1)[0].strip()
        return speakable, full_text
    return full_text, full_text


def _wait_for_debug_port(port: int, timeout: float = DEFAULT_STARTUP_TIMEOUT):
    """Polls Chrome's CDP endpoint until it responds. A fixed sleep can be too
    short if Chrome is slow to start, or silently succeed-but-fail if the flag
    got ignored (see note in launch_monitored_chrome) -- polling catches both."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            requests.get(f"http://localhost:{port}/json/version", timeout=1)
            return
        except requests.exceptions.RequestException:
            time.sleep(0.3)
    raise TimeoutError(
        f"Chrome never opened its remote debugging port ({port}) within {timeout}s.\n"
        "Most likely cause: another Chrome window was already open, so this launch got "
        "silently handed off to that existing process instead of starting fresh with "
        "the debug flag. Close ALL Chrome windows first, then try again."
    )


def launch_monitored_chrome(chrome_path: str, target_url: str, debug_port: int = DEBUG_PORT_DEFAULT,
                             user_data_dir: str = None, startup_timeout: float = DEFAULT_STARTUP_TIMEOUT):
    """Spawns your real Chrome with remote debugging enabled, pointed at target_url.

    IMPORTANT: close any already-running Chrome windows before calling this. Chrome
    silently ignores --remote-debugging-port if it just hands the URL off to an
    existing process -- using a dedicated user_data_dir (as below) is what forces
    Chrome to actually start a new, separate instance.
    """
    user_data_dir = user_data_dir or os.path.join(
        os.environ.get("USERPROFILE", "C:"), "Temp", "pw-profile"
    )

    proc = subprocess.Popen([
        str(chrome_path),
        f"--remote-debugging-port={debug_port}",
        f"--user-data-dir={user_data_dir}",
        target_url,
    ])
    _wait_for_debug_port(debug_port, startup_timeout)
    return proc


def send_message_via_browser(page, payload_text: str) -> bool:
    """Types payload_text into ICA's chat box and submits it with Enter.

    Does NOT wait for a response -- call wait_for_ica_response() afterward.
    Returns True if the message was submitted, False on error.
    """
    try:
        page.wait_for_selector(CHAT_BOX_SELECTOR, timeout=10000)
        page.click(CHAT_BOX_SELECTOR)
        page.fill(CHAT_BOX_SELECTOR, payload_text)
        time.sleep(0.15)
        page.press(CHAT_BOX_SELECTOR, "Enter")
        return True
    except Exception as e:
        print(f"[Browser Interaction Error]: {e}")
        return False


def count_response_bubbles(page) -> int:
    """Counts current response bubble elements on the page. Reads no text content.
    Uses Locator.count() (re-resolves live) rather than query_selector_all
    (a frozen snapshot) -- important since streaming UIs often replace bubble
    DOM nodes entirely rather than mutating them in place."""
    return page.locator(BUBBLE_SELECTORS).count()


def wait_for_ica_response(page, before_count: int, max_attempts: int = 100, poll_interval: float = 0.1) -> bool:
    """Presence-only check: waits until the number of response bubbles increases
    beyond before_count, meaning ICA has produced a new output.

    Returns True once a new bubble is detected, False if it timed out
    (max_attempts * poll_interval seconds).
    """
    heartbeat_every = max(1, int(5 / poll_interval))  # print a heartbeat roughly every 5s
    for attempt in range(max_attempts):
        time.sleep(poll_interval)
        try:
            current_count = count_response_bubbles(page)
        except Exception as e:
            print(f"[Warning] Error checking bubble count (retrying): {e}")
            continue

        if current_count > before_count:
            return True

        if attempt > 0 and attempt % heartbeat_every == 0:
            elapsed = attempt * poll_interval
            print(f"  ...still waiting for a new reply bubble ({elapsed:.0f}s elapsed, "
                  f"count={current_count}, need > {before_count})")

    print("[Warning] Timed out waiting for ICA response -- proceeding anyway.")
    return False


def get_latest_reply_text(page, settle_seconds: float = 1.5, max_wait_seconds: float = 60) -> str:
    """Reads the text of the most recent response bubble, waiting for streaming
    to finish (text stops changing for settle_seconds) before returning it.

    Early-exit optimization: if SESSION_END_MARKER ("--以上--") appears mid-stream,
    returns immediately with the text up to that point, without waiting for the
    rest of the (long) Feedback Report to finish rendering. This is safe because
    LLM streaming is append-only -- text before an already-appeared marker is
    guaranteed final, it will never be retroactively edited by later streaming.
    This is what lets TTS start speaking the closing line right away instead of
    waiting through the whole report's render time first.

    Uses a Locator (re-resolves against the live DOM on every call) rather than
    a static ElementHandle grabbed once -- if the bubble node gets swapped out
    (e.g. an empty streaming placeholder replaced by the filled-in message),
    a static handle would keep reading the old, empty node forever. A Locator
    re-finds ".last" fresh each poll, so it always reads whatever is currently
    the last matching element, even if that's a different DOM node than before.

    Only needed for kaiwa practice's speak-back loop -- nihongo-interpreter
    doesn't need this since a human reads the reply directly on screen.
    """
    bubble_loc = page.locator(BUBBLE_SELECTORS)
    if bubble_loc.count() == 0:
        return ""

    deadline = time.time() + max_wait_seconds
    prev_raw_text = ""
    settle_start = None
    loop_count = 0
    heartbeat_every = int(5 / 0.3)  # print a heartbeat roughly every 5s
    while time.time() < deadline:
        loop_count += 1
        try:
            current_raw_text = bubble_loc.last.inner_text()
        except Exception as e:
            # Node was mid-swap when we tried to read it -- just retry next poll.
            current_raw_text = prev_raw_text
            if loop_count % heartbeat_every == 0:
                print(f"  ...error reading bubble text (retrying): {e}")

        if SESSION_END_MARKER in current_raw_text:
            print("  ...session-end marker detected -- speaking closing line now "
                  "(not waiting for the full report to finish rendering).")
            return _clean_reply_text(current_raw_text)

        if current_raw_text and current_raw_text == prev_raw_text:
            if settle_start is None:
                settle_start = time.time()
            elif time.time() - settle_start >= settle_seconds:
                break
        else:
            settle_start = None
        prev_raw_text = current_raw_text

        if loop_count % heartbeat_every == 0:
            preview = (prev_raw_text[:40] + "...") if prev_raw_text else "(empty so far)"
            print(f"  ...waiting for reply text to settle: {preview!r}")

        time.sleep(0.3)

    if not prev_raw_text:
        print("[Warning] Extracted empty reply text -- BUBBLE_SELECTORS may be "
              "matching the wrong element on ICA's page.")

    return _clean_reply_text(prev_raw_text)