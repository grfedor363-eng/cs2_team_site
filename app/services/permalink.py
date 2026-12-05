import json
import secrets
import string
from pathlib import Path

import requests

BASE = "https://rentry.co"
DEFAULT_SLUG = "puzotryasbi"
STATE_FILE = "permalink.json"


class PermalinkError(Exception):
    pass


def _state_path(base_dir):
    return Path(base_dir) / "instance" / STATE_FILE


def _post(path, payload):
    last_error = None
    for _ in range(3):
        try:
            response = requests.post(BASE + path, data=payload, timeout=30)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
    raise PermalinkError(f"Rentry не ответил: {last_error}")


def _page_text(public_url):
    return (
        "# CS2 команда puzotryasbI\n\n"
        f"[ОТКРЫТЬ САЙТ КОМАНДЫ]({public_url})\n\n"
        f"Прямая ссылка: {public_url}\n\n"
        "Если сайт не открывается — команда выключила компьютер или перезапустила туннель. "
        "Напишите в чат, и его поднимут.\n"
    )


def ensure_permalink(base_dir):
    path = _state_path(base_dir)
    if path.exists():
        state = json.loads(path.read_text(encoding="utf-8"))
        return f"{BASE}/{state['slug']}", state

    edit_code = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))
    slug = DEFAULT_SLUG
    for attempt in range(5):
        candidate = slug if attempt == 0 else f"{slug}{secrets.token_hex(2)}"
        try:
            data = _post(
                "/api/new",
                {
                    "text": _page_text("Сайт запускается..."),
                    "url": candidate,
                    "edit_code": edit_code,
                },
            )
        except PermalinkError:
            continue
        state = {
            "slug": candidate,
            "edit_code": edit_code,
            "url": data.get("url", f"{BASE}/{candidate}"),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        return state["url"], state

    raise PermalinkError("не удалось создать постоянную страницу Rentry")


def update_permalink(base_dir, public_url):
    url, state = ensure_permalink(base_dir)
    try:
        _post(
            f"/api/edit/{state['slug']}",
            {
                "edit_code": state["edit_code"],
                "text": _page_text(public_url),
                "update_mode": "upsert",
            },
        )
    except PermalinkError:
        return url, False
    return url, True
