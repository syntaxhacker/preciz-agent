"""Create a Short Iron Condor using today's H/L via Playwright.

Loads Short Iron Condor, adjusts to target strikes using async JS click pattern,
saves as draft portfolio, and verifies.
"""
import re
import sys
import rookiepy
from playwright.sync_api import sync_playwright

COOKIE_DOMAINS = ["sensibull.com", "web.sensibull.com"]
BASE_URL = "https://web.sensibull.com"

TARGET_STRIKES = [23850, 23900, 23950, 24000]


def load_cookies(domains):
    for domain in domains:
        for fn in (rookiepy.chrome,):
            try:
                raw = list(fn([domain]))
                if raw:
                    return [
                        {"name": c["name"], "value": c["value"], "domain": f".{domain}", "path": "/"}
                        for c in raw
                    ]
            except Exception:
                continue
    return []


def get_current_strikes(page):
    return page.evaluate("""() =>
        [...document.querySelectorAll('input.strike-input')]
            .map(i => parseFloat(i.value))
            .filter(v => v >= 20000)
    """)


def read_strategy_state(page):
    """Read all leg details: B/S, strike, type."""
    return page.evaluate("""() => {
        const legs = [];
        document.querySelectorAll('input.strike-input').forEach(inp => {
            const v = parseFloat(inp.value);
            if (v < 20000) return;
            const row = inp.closest('div')?.parentElement;
            const text = row?.textContent || '';
            const bs = text.match(/^\\s*([BS])/);
            const type = text.match(/(PE|CE)/);
            legs.push({
                bs: bs ? bs[1] : '?',
                strike: v,
                type: type ? type[1] : '?',
            });
        });
        return legs;
    }""")


def adjust_strikes(page, target_strikes):
    current = get_current_strikes(page)
    print(f"Current strikes: {current}")

    adjustments = list(zip(current, target_strikes))
    print(f"Target strikes:  {target_strikes}")

    page.evaluate("""(adjustments) => {
        async function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

        async function adjustStrike(fromValue, toValue) {
            const direction = toValue > fromValue ? 'up' : 'down';
            const steps = Math.abs(toValue - fromValue) / 50;
            if (steps === 0) return;

            for (let step = 0; step < steps; step++) {
                const currentVal = fromValue + (direction === 'up' ? step * 50 : -step * 50);
                const inputs = document.querySelectorAll('input[type="number"]');
                let targetInput = null;
                for (const inp of inputs) {
                    if (parseFloat(inp.value) === currentVal && inp.className && inp.className.includes('strike-input')) {
                        targetInput = inp;
                        break;
                    }
                }
                if (!targetInput) {
                    console.log('Input not found at step', step, 'value', currentVal);
                    break;
                }
                const children = Array.from(targetInput.parentElement.children);
                const idx = children.indexOf(targetInput);
                const btn = children[direction === 'up' ? idx + 1 : idx - 1];
                if (btn && btn.tagName === 'BUTTON') {
                    btn.click();
                    await sleep(150);
                } else {
                    console.log('Button not found at step', step);
                    break;
                }
            }
        }

        for (const [from, to] of adjustments) {
            if (from !== to) {
                return adjustStrike(from, to);
            }
        }
    }""", adjustments)
    page.wait_for_timeout(500)

    final = get_current_strikes(page)
    print(f"Final strikes:   {final}")
    if final == target_strikes:
        print("✅ Strikes adjusted correctly!")
        return True
    else:
        print(f"⚠️  Strike mismatch! Expected {target_strikes}, got {final}")
        return False


def fill_dialog_inputs(page, portfolio_name, strategy_name):
    """Fill portfolio and strategy name in 'Create new portfolio' dialog.

    Uses the stable `div[role="dialog"] input` selector pattern.
    """
    page.evaluate("""({portfolioName, strategyName}) => {
        const inputs = document.querySelectorAll('div[role="dialog"] input');
        if (inputs.length >= 2) {
            const native = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
            native.call(inputs[0], portfolioName);
            inputs[0].dispatchEvent(new Event('input', { bubbles: true }));
            native.call(inputs[1], strategyName);
            inputs[1].dispatchEvent(new Event('input', { bubbles: true }));
        }
    }""", {"portfolioName": portfolio_name, "strategyName": strategy_name})
    page.wait_for_timeout(300)


def main():
    cookies = load_cookies(COOKIE_DOMAINS)
    print(f"Cookies: {len(cookies)}")

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False,
            args=["--disable-blink-features=AutomationControlled"])
        ctx = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/148.0.0.0 Safari/537.36",
        )
        if cookies:
            ctx.add_cookies(cookies)

        page = ctx.new_page()

        page.goto(f"{BASE_URL}/option-strategy-builder?instrument_symbol=NIFTY",
                  wait_until="networkidle", timeout=30000)

        if "login" in page.inner_text("body").lower():
            print("Login required")
            browser.close()
            sys.exit(1)
        print("Logged in ✓")

        page.locator("text=Neutral").first.click()
        page.wait_for_timeout(500)
        page.locator("text=Short Iron Condor").first.click()
        page.wait_for_timeout(2000)

        body = page.inner_text("body")
        if "4 selected" not in body:
            print(f"Strategy not loaded:\n{body[:500]}")
            browser.close()
            sys.exit(1)
        print("Short Iron Condor loaded ✓")

        if not adjust_strikes(page, TARGET_STRIKES):
            browser.close()
            sys.exit(1)

        page.locator("button:has-text('Add to Drafts')").first.click()
        page.wait_for_timeout(1000)

        page.locator("button:has-text('Create new')").first.click()
        page.wait_for_timeout(500)

        fill_dialog_inputs(page, "iron condor h/l", "23850-23900-23950-24000 condor")

        page.locator("button:has-text('Create'):not([disabled])").first.click()
        page.wait_for_timeout(1000)

        # Step 3: Confirm trades dialog
        page.locator("button:has-text('Confirm')").click()
        page.wait_for_timeout(1000)

        # Step 4: Success dialog
        success = page.locator("text=Draft orders added")
        if success.is_visible():
            print("✅ Draft creation confirmed")
        else:
            print("⚠️ Success dialog not found")

        page.goto(f"{BASE_URL}/draft-portfolios", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(2000)
        body_text = page.inner_text("body")
        if "iron condor h/l" in body_text:
            print("✅ Portfolio verified in draft list")
        else:
            print("⚠️ Portfolio not found in list")

        input("Press Enter to close browser...")
        browser.close()


if __name__ == "__main__":
    main()
