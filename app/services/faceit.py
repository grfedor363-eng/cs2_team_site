import json
import re

import requests
from bs4 import BeautifulSoup
from flask import current_app

from ..extensions import db
from ..models import FaceitStats, utcnow

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "Accept": "application/json,text/html;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


class FaceitError(Exception):
    """FACEIT inaccessible or data cannot be parsed."""


def _get(url, timeout):
    try:
        response = requests.get(url, headers=HEADERS, timeout=timeout)
        if response.status_code in (403, 429):
            raise FaceitError(f"FACEIT заблокировал запрос (HTTP {response.status_code})")
        response.raise_for_status()
        return response
    except requests.RequestException as exc:
        raise FaceitError(f"нет ответа от FACEIT: {exc}") from exc


def _find_value(obj, keys):
    if isinstance(obj, dict):
        for key in keys:
            if key in obj and isinstance(obj[key], (str, int, float)) and obj[key] != "":
                return obj[key]
        for value in obj.values():
            found = _find_value(value, keys)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for value in obj:
            found = _find_value(value, keys)
            if found is not None:
                return found
    return None


def _as_float(value):
    if value is None:
        return None
    if isinstance(value, str):
        match = re.search(r"-?\d+[.,]?\d*", value)
        if not match:
            return None
        value = match.group(0).replace(",", ".")
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _profile_html(nickname, timeout):
    response = _get(f"https://www.faceit.com/en/players/{nickname}", timeout)
    return response.text


def _avatar_from_html(html):
    soup = BeautifulSoup(html, "html.parser")
    meta = soup.find("meta", attrs={"property": "og:image"})
    return meta.get("content") if meta and meta.get("content") else None


def _id_from_html(html):
    match = re.search(r'"(?:guid|userId|user_id|playerId|player_id|faceitId)"\s*:\s*"([^"]+)"', html)
    return match.group(1) if match else None


def _stats_from_html(html):
    match = re.search(
        r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    if not match:
        return {}
    try:
        data = json.loads(match.group(1))
    except ValueError:
        return {}
    return {
        "elo": _find_value(data, ("faceitElo", "faceit_elo", "elo", "rating")),
        "kd": _find_value(data, ("k/d", "K/D Ratio", "kd", "kdratio")),
        "winrate": _find_value(data, ("winrate%", "Win Rate %", "winrate", "winRate")),
        "matches": _find_value(data, ("matches", "Matches", "totalMatches")),
    }


def _resolve_guid(player, timeout):
    if player.faceit_id:
        return player.faceit_id.strip()

    nickname = (player.faceit_nickname or player.nickname or "").strip()
    if not nickname:
        raise FaceitError("не указан FACEIT ник")

    errors = []
    for url in (
        f"https://api.faceit.com/core/v1/nicknames/{nickname}",
        f"https://api.faceit.com/core/v1/nicknames?nickname={nickname}",
    ):
        try:
            payload = _get(url, timeout).json()
        except (FaceitError, ValueError) as exc:
            errors.append(str(exc))
            continue
        guid = _find_value(payload, ("guid", "player_id", "playerId", "user_id", "userId", "id"))
        if guid:
            return str(guid)

    try:
        html = _profile_html(nickname, timeout)
    except FaceitError as exc:
        errors.append(str(exc))
        html = ""
    guid = _id_from_html(html) if html else None
    if guid:
        return guid

    raise FaceitError(
        "не удалось определить FACEIT ID — укажите его в карточке игрока в админке"
        + (f" ({errors[-1]})" if errors else "")
    )


def _fetch_stats(guid, timeout):
    result = {}
    for url in (
        f"https://api.faceit.com/core/v1/users/{guid}/stats/cs2",
        f"https://api.faceit.com/core/v1/users/{guid}/stats/csgo",
        f"https://api.faceit.com/core/v1/users/{guid}",
    ):
        try:
            payload = _get(url, timeout).json()
        except (FaceitError, ValueError):
            continue
        candidate = {
            "elo": _find_value(payload, ("faceitElo", "faceit_elo", "elo", "rating")),
            "kd": _find_value(payload, ("k/d", "K/D Ratio", "kd", "kdratio")),
            "winrate": _find_value(payload, ("winrate%", "Win Rate %", "winrate", "winRate")),
            "matches": _find_value(payload, ("matches", "Matches", "totalMatches")),
        }
        for key, value in candidate.items():
            if result.get(key) is None and value is not None:
                result[key] = value
    return result


def _fetch_recent(guid, timeout):
    try:
        payload = _get(
            f"https://api.faceit.com/core/v1/users/{guid}/matches?game=cs2&limit=20",
            timeout,
        ).json()
    except (FaceitError, ValueError):
        return []

    items = payload.get("payload") if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        return []

    recent = []
    for item in items[:20]:
        if not isinstance(item, dict):
            continue
        raw = item.get("result")
        if isinstance(raw, dict):
            raw = _find_value(raw, ("W", "L", "result", "outcome"))
        if isinstance(raw, str):
            letter = raw.strip().upper()[:1]
        elif raw is True:
            letter = "W"
        elif raw is False:
            letter = "L"
        else:
            letter = ""
        score = item.get("score") or item.get("result_score") or ""
        recent.append(
            {
                "result": letter if letter in ("W", "L") else "?",
                "map": item.get("map") or "",
                "score": str(score),
            }
        )
    return recent


OFFICIAL_BASE = "https://open.faceit.com/data/v4"


def _official_get(path, api_key, timeout):
    try:
        response = requests.get(
            OFFICIAL_BASE + path,
            headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise FaceitError(f"нет ответа от FACEIT API: {exc}") from exc
    if response.status_code in (401, 403):
        raise FaceitError("FACEIT API ключ недействителен или не имеет доступа")
    if response.status_code == 404:
        return None
    try:
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as exc:
        raise FaceitError(f"ошибка ответа FACEIT API: {exc}") from exc


def _official_recent(player_id, api_key, timeout):
    payload = _official_get(
        f"/players/{player_id}/matches?game=cs2&limit=20", api_key, timeout
    )
    items = payload.get("items", []) if isinstance(payload, dict) else []
    recent = []
    for item in items[:20]:
        raw = _find_value(item, ("result", "winner", "outcome"))
        letter = str(raw).strip().upper()[:1] if raw is not None else ""
        recent.append(
            {
                "result": letter if letter in ("W", "L") else "?",
                "map": str(item.get("map") or "")[:80],
                "score": str(item.get("score") or "")[:20],
            }
        )
    return recent


def _store(player, elo, kd, winrate, matches, recent, avatar, source):
    record = FaceitStats.query.filter_by(player_id=player.id).first()
    if record is None:
        record = FaceitStats(player_id=player.id)
        db.session.add(record)

    if elo is not None:
        record.elo = int(round(elo))
    if kd is not None:
        record.kd = round(kd, 2)
    if winrate is not None:
        record.winrate = round(winrate, 1)
    if matches is not None:
        record.matches = int(round(matches))
    if recent:
        record.set_recent(recent)
    if avatar:
        record.avatar_url = avatar
    record.source = source
    record.last_error = None
    record.updated_at = utcnow()
    db.session.commit()

    return {
        "elo": record.elo,
        "kd": record.kd,
        "winrate": record.winrate,
        "matches": record.matches,
        "recent": record.get_recent(),
    }


def refresh_player(player, timeout=None):
    timeout = timeout or 10
    api_key = current_app.config.get("FACEIT_API_KEY")

    if api_key:
        nickname = (player.faceit_nickname or player.nickname or "").strip()
        profile = _official_get(f"/players?nickname={nickname}&game=cs2", api_key, timeout)
        if profile:
            player_id = profile.get("player_id")
            games = profile.get("games", {}) or {}
            cs2 = games.get("cs2", {}) if isinstance(games, dict) else {}
            lifetime = {}
            stats = _official_get(f"/players/{player_id}/stats/cs2", api_key, timeout)
            if isinstance(stats, dict) and isinstance(stats.get("lifetime"), dict):
                lifetime = stats["lifetime"]

            elo = _as_float(cs2.get("faceit_elo") if isinstance(cs2, dict) else None)
            kd = _as_float(_find_value(lifetime, ("Average K/D Ratio", "Average K/D", "K/D Ratio")))
            winrate = _as_float(_find_value(lifetime, ("Win Rate %", "Win Rate")))
            matches = _as_float(_find_value(lifetime, ("Total Matches", "Matches")))

            if elo is not None or kd is not None or winrate is not None:
                return _store(
                    player,
                    elo,
                    kd,
                    winrate,
                    matches,
                    _official_recent(player_id, api_key, timeout),
                    profile.get("avatar"),
                    "official-api",
                )

    guid = _resolve_guid(player, timeout)
    stats = _fetch_stats(guid, timeout)

    nickname = (player.faceit_nickname or player.nickname or "").strip()
    avatar = None
    if not any(stats.get(k) is not None for k in ("elo", "kd", "winrate")):
        try:
            html = _profile_html(nickname, timeout)
        except FaceitError:
            html = ""
        if html:
            for key, value in _stats_from_html(html).items():
                if stats.get(key) is None and value is not None:
                    stats[key] = value
            avatar = _avatar_from_html(html)

    elo = _as_float(stats.get("elo"))
    kd = _as_float(stats.get("kd"))
    winrate = _as_float(stats.get("winrate"))
    matches = _as_float(stats.get("matches"))

    if elo is None and kd is None and winrate is None:
        raise FaceitError(
            "FACEIT не вернул статистику (сайт может блокировать автоматические запросы) — "
            "введите показатели вручную в админке"
        )

    return _store(
        player,
        elo,
        kd,
        winrate,
        matches,
        _fetch_recent(guid, timeout),
        avatar,
        "parser",
    )
