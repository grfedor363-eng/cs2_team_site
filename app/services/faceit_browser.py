import re

FACEIT_PROFILE = "https://www.faceit.com/cs/players/{nickname}"


class BrowserFaceitError(Exception):
    """FACEIT profile cannot be read in a local browser."""


def parse_elo_from_text(text):
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line or not re.fullmatch(r"[\d][\d,.\s]*", line):
            continue
        value = int(re.sub(r"\D", "", line))
        if 100 <= value <= 10000:
            return value
    return None


def _elo_from_page(page):
    locator = page.locator("[class*='EloBlock']")
    if locator.count():
        elo = parse_elo_from_text(locator.first.inner_text(timeout=5000))
        if elo:
            return elo
    return parse_elo_from_text(page.locator("body").inner_text(timeout=5000))


def _is_challenge(page):
    try:
        title = page.title() or ""
        start = page.locator("body").inner_text(timeout=3000)[:300].lower()
    except Exception:
        return True
    return "just a moment" in title.lower() or "security verification" in start


def _launch_browser(playwright, headless, offscreen=False):
    args = ["--window-position=-2400,-2400", "--window-size=800,600"] if offscreen else []
    for channel in ("msedge", "chrome"):
        try:
            return playwright.chromium.launch(channel=channel, headless=headless, args=args)
        except Exception:
            continue
    return None


def fetch_one(page, nickname, attempts=3, pause_ms=6000, challenge_wait_ms=15000):
    url = FACEIT_PROFILE.format(nickname=nickname)
    last_error = "профиль не найден или ELO недоступен без входа"
    for attempt in range(1, attempts + 1):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(pause_ms)
            if _is_challenge(page):
                page.wait_for_timeout(challenge_wait_ms)
                if _is_challenge(page):
                    last_error = "проверка Cloudflare не прошла"
                    continue
            elo = _elo_from_page(page)
            if elo:
                return {"elo": elo, "url": url}
            last_error = "профиль не найден или ELO скрыт"
        except Exception as exc:
            last_error = f"браузер не смог открыть профиль: {exc}"
    raise BrowserFaceitError(f"{last_error} (попыток: {attempts})")


def fetch_profiles(
    nicknames,
    headless=False,
    attempts=3,
    pause_ms=6000,
    challenge_wait_ms=15000,
    offscreen=False,
):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise BrowserFaceitError(
            "не установлен playwright: выполните python -m pip install playwright"
        ) from exc

    results = {}
    with sync_playwright() as playwright:
        browser = _launch_browser(playwright, headless, offscreen=offscreen)
        if browser is None:
            raise BrowserFaceitError("не найден установленный Chrome или Edge")

        for nickname in nicknames:
            context = None
            try:
                context = browser.new_context(locale="en-US")
                page = context.new_page()
                results[nickname] = fetch_one(
                    page,
                    nickname,
                    attempts=attempts,
                    pause_ms=pause_ms,
                    challenge_wait_ms=challenge_wait_ms,
                )
            except Exception as exc:
                results[nickname] = {"error": str(exc)}
            finally:
                if context is not None:
                    try:
                        context.close()
                    except Exception:
                        pass

            if results[nickname].get("error"):
                try:
                    browser.close()
                except Exception:
                    pass
                try:
                    browser = _launch_browser(playwright, headless, offscreen=offscreen)
                except Exception:
                    browser = None
                if browser is None:
                    break

        try:
            browser.close()
        except Exception:
            pass
    return results
