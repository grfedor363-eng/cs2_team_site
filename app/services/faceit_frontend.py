from urllib.parse import quote

import requests

from .faceit import _store

BASE = "https://www.faceit.com/api"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


class FaceitFrontendError(Exception):
    pass


def _get(path):
    try:
        response = requests.get(BASE + path, headers=HEADERS, timeout=10)
    except requests.RequestException as exc:
        raise FaceitFrontendError(f"нет ответа от FACEIT: {exc}") from exc
    if response.status_code == 404:
        raise FaceitFrontendError("Ник не найден")
    if response.status_code in (403, 429):
        raise FaceitFrontendError(f"FACEIT временно блокирует запросы (HTTP {response.status_code})")
    try:
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as exc:
        raise FaceitFrontendError(f"ошибка ответа FACEIT: {exc}") from exc


def refresh_player_frontend(player):
    nickname = (player.faceit_nickname or player.nickname or "").strip()
    if not nickname:
        raise FaceitFrontendError("у игрока не указан FACEIT-ник")

    try:
        data = _get(f"/users/v1/nicknames/{quote(nickname, safe='')}")
    except FaceitFrontendError as exc:
        if str(exc) == "Ник не найден":
            raise FaceitFrontendError(
                f"ник «{nickname}» не найден на FACEIT — проверьте FACEIT-ник в карточке игрока"
            ) from exc
        raise
    payload = data.get("payload") or {}
    if not payload.get("id"):
        raise FaceitFrontendError(f"FACEIT-ник «{nickname}» не найден")

    games = payload.get("games") or {}
    cs2 = games.get("cs2") or {}
    elo = cs2.get("faceit_elo")
    if elo is None:
        raise FaceitFrontendError(f"у «{nickname}» нет статистики CS2 на FACEIT")

    matches = None
    try:
        skills = _get(f"/skills/v4/skills?user_ids={payload['id']}&game=cs2")
        items = skills.get("payload") or []
        if items and isinstance(items[0], dict):
            matches = (items[0].get("game_skill") or {}).get("ranked_match_count")
    except FaceitFrontendError:
        pass

    result = _store(
        player,
        elo,
        None,
        None,
        matches,
        [],
        payload.get("avatar"),
        "frontend-api",
    )
    result["skill_level"] = cs2.get("skill_level")
    return result
