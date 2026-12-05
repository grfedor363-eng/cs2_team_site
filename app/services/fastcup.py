import re
from datetime import datetime, timedelta

import requests
from bs4 import BeautifulSoup

BASE = "https://cs2.fastcup.net"
TEAM_SLUG = "pokoyo228"
TEAM_NAME = "puzotryasbI"
KNOWN_MATCH_IDS = ("28241827", "28241858")
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept-Language": "en-US,en;q=0.9"}


class FastcupError(Exception):
    pass


def _get(path):
    try:
        response = requests.get(BASE + path, headers=HEADERS, timeout=20)
        response.raise_for_status()
        return response.text
    except requests.RequestException as exc:
        raise FastcupError(f"FASTCUP недоступен: {exc}") from exc


def _soup(path):
    return BeautifulSoup(_get(path), "html.parser")


def _clean(soup):
    for tag in soup(["script", "style"]):
        tag.decompose()
    return soup.get_text(" ", strip=True)


def _parse_date(text):
    match = re.search(r"(yesterday|today)\s+at\s+(\d{1,2}:\d{2})", text, re.I)
    if match:
        day = datetime.now().date()
        if match.group(1).lower() == "yesterday":
            day -= timedelta(days=1)
        return datetime.strptime(f"{day} {match.group(2)}", "%Y-%m-%d %H:%M")
    match = re.search(r"(\d{1,2})\s+(\w+)\s+at\s+(\d{1,2}:\d{2})", text)
    if match:
        try:
            return datetime.strptime(
                f"{datetime.now().year} {match.group(1)} {match.group(2)} {match.group(3)}",
                "%Y %d %b %H:%M",
            )
        except ValueError:
            pass
    return datetime.now().replace(minute=0, second=0, microsecond=0)


def _team_tournaments():
    soup = _soup(f"/{TEAM_SLUG}/tournaments/all")
    found = {}
    for anchor in soup.find_all("a", href=True):
        match = re.fullmatch(r"/tournaments/(\d+)", anchor["href"])
        if match:
            title = (anchor.get_text(" ", strip=True) or "").split("Finished")[0].strip()
            parts = title.split()
            if len(parts) >= 2 and parts[-1] in parts[:-1]:
                title = " ".join(parts[:-1])
            if title:
                found[match.group(1)] = title
    if not found:
        raise FastcupError("не удалось найти турниры команды на FASTCUP")
    return found


def _team_match_ids():
    matches = []
    for tournament_id, tournament_title in _team_tournaments().items():
        soup = _soup(f"/tournaments/{tournament_id}")
        stage = None
        for anchor in soup.find_all("a", href=True):
            found = re.fullmatch(rf"/tournaments/{tournament_id}/matches/(\d+)/finished", anchor["href"])
            if found:
                stage = found.group(1)
                break
        if not stage:
            continue
        match_list = _soup(f"/tournaments/{tournament_id}/matches/{stage}/finished")
        for anchor in match_list.find_all("a", href=True):
            found = re.fullmatch(r"/matches/(\d+)", anchor["href"])
            if found and TEAM_NAME in anchor.get_text(" ", strip=True):
                matches.append((found.group(1), tournament_title))
    return matches


def _parse_match(match_id, tournament_title):
    soup = _soup(f"/matches/{match_id}")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    teams = re.search(r"(.+?)\s+vs\s+(.+?)\s+·", title)
    if not teams:
        raise FastcupError(f"не удалось прочитать команды матча {match_id}")
    left, right = teams.group(1).strip(), teams.group(2).strip()

    text = _clean(soup)
    scores = re.search(r"\b(\d+)\s+([A-Za-z0-9_]+)\s+5v5\s+(\d+)\s+(\d+)\b", text)
    map_name = scores.group(2) if scores else ""
    left_score = int(scores.group(3)) if scores else 0
    right_score = int(scores.group(4)) if scores else 0

    players = [
        {
            "nickname": nickname.strip(),
            "rating": int(rating),
            "kills": int(kills),
            "deaths": int(deaths),
            "assists": int(assists),
        }
        for nickname, rating, kills, deaths, assists in re.findall(
            r"M\s+(.+?)\s+(\d{3,4})\s+(\d+)/(\d+)/(\d+)", text
        )
    ]

    our_team_is_right = TEAM_NAME.lower() in right.lower()
    if our_team_is_right:
        opponent, our_score, opponent_score = left, right_score, left_score
        our_players, opponent_players = players[len(players) // 2:], players[:len(players) // 2]
    else:
        opponent, our_score, opponent_score = right, left_score, right_score
        our_players, opponent_players = players[:len(players) // 2], players[len(players) // 2:]

    for item in our_players:
        item["team"] = TEAM_NAME
        item["map_name"] = map_name
    for item in opponent_players:
        item["team"] = opponent
        item["map_name"] = map_name

    return {
        "match_id": match_id,
        "opponent": opponent,
        "tournament": tournament_title,
        "start_at": _parse_date(text),
        "map_name": map_name,
        "score": f"{our_score}:{opponent_score}",
        "url": f"{BASE}/matches/{match_id}",
        "players": our_players + opponent_players,
    }


def fetch_team_matches(extra_ids=()):
    found = dict(_team_match_ids())
    for match_id in (*KNOWN_MATCH_IDS, *extra_ids):
        match_id = str(match_id)
        if match_id not in found:
            found[match_id] = "WINLINE High Five"
    result = []
    for match_id, tournament_title in found.items():
        result.append(_parse_match(match_id, tournament_title))
    return result


def sync_matches(extra_ids=()):
    from ..extensions import db
    from ..models import Match, MatchStats

    matches = fetch_team_matches(extra_ids)
    if not matches:
        raise FastcupError("матчи команды на FASTCUP не найдены")

    for old in Match.query.all():
        db.session.delete(old)
    db.session.flush()

    for item in matches:
        match = Match(
            opponent=item["opponent"],
            tournament=item["tournament"],
            start_at=item["start_at"],
            match_format="BO1",
            map_pool=item["map_name"],
            fastcup_url=item["url"],
            score=item["score"],
            status="ended",
            notes=f"Матч FASTCUP #{item['match_id']}",
        )
        db.session.add(match)
        db.session.flush()
        for player in item["players"]:
            db.session.add(
                MatchStats(
                    match_id=match.id,
                    nickname=player["nickname"],
                    team=player["team"],
                    kills=player["kills"],
                    deaths=player["deaths"],
                    assists=player["assists"],
                    rating=player["rating"],
                    map_name=player["map_name"],
                )
            )
    db.session.commit()
    return len(matches)
