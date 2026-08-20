"""Diagnostic v2: launches its own Chrome, lets you chat with RIE, then scans
ALL elements matching a broad 'bubble' pattern to find which specific class
actually holds the message text (vs. button/icon wrapper divs).

Self-contained -- doesn't depend on main.py already running. Run it on its own:

    py debug_selectors.py
"""
from playwright.sync_api import sync_playwright

from core.browser_engine import CHAT_BOX_SELECTOR, launch_monitored_chrome
from core.config_loader import load_config

config = load_config()
chrome_cfg = config.get("chrome", {})
chrome_path = chrome_cfg.get("chrome_path", "")
debug_port = chrome_cfg.get("debug_port", 9222)
ica_url = config.get("ICA_URL", {}).get("base_url", "")

# Broadened based on what we found: ICA uses "answer-bubble" naming (BEM-style),
# not "message-content"/"markdown"/"streaming". Cast a wider net this round.
SCAN_SELECTOR = "div[class*='bubble'], div[class*='answer'], div[class*='response'], div[class*='chat']"

print("Launching Chrome...")
proc = launch_monitored_chrome(chrome_path, ica_url, debug_port)

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp(f"http://localhost:{debug_port}")
    context = browser.contexts[0]
    page = context.pages[0]
    if page.url != ica_url:
        page.goto(ica_url)

    print("\n==========================================================")
    print("1. Complete your SSO login.")
    print("2. Open a fresh ICA chat.")
    print("3. Click + then Insert Assistant & Agent.")
    print("4. Select RIE Assistant.")
    print("5. Type a message to RIE YOURSELF (e.g. 'konnichiwa') and send it.")
    print("6. Wait until RIE's reply fully finishes appearing on screen.")
    print("==========================================================")
    input("\nPress ENTER once you can see RIE's reply on screen...")

    print("\n" + "=" * 70)
    print(f"Current page URL: {page.url}")
    print("=" * 70)

    loc = page.locator(SCAN_SELECTOR)
    count = loc.count()
    print(f"\nScanning {count} elements matching: {SCAN_SELECTOR}\n")

    print("--- Elements WITH non-empty text (these are candidates) ---")
    found_any = False
    for i in range(count):
        el = loc.nth(i)
        try:
            text = el.inner_text().strip()
        except Exception:
            continue
        if text:
            found_any = True
            try:
                class_name = el.evaluate("el => el.className")
            except Exception:
                class_name = "<error>"
            print(f"\n[{i}] class={class_name!r}")
            print(f"     text={text[:150]!r}")
    if not found_any:
        print("(none found with this scan pattern)")

    print("\n\n--- ALL class names seen (deduplicated, for reference) ---")
    seen_classes = set()
    for i in range(count):
        el = loc.nth(i)
        try:
            class_name = el.evaluate("el => el.className")
            if isinstance(class_name, str):
                seen_classes.add(class_name)
        except Exception:
            pass
    for c in sorted(seen_classes):
        print(f"  {c}")

    print("\n--- Chat input box check ---")
    input_loc = page.locator(CHAT_BOX_SELECTOR)
    print(f"CHAT_BOX_SELECTOR matches: {input_loc.count()}")

    print("\nDone. Paste this whole output back so we can pick the right selector.")
    input("\nPress ENTER to close this diagnostic browser...")
    browser.close()
    proc.terminate()