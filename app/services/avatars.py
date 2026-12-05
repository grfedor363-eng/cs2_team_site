import re

import requests
from bs4 import BeautifulSoup

from ..extensions import db
from ..models import Player

MEMBERS_URL = "https://cs2.fastcup.net/pokoyo228/members"
HEADERS = {"User-Agent": "Mozilla/5.0"}
AVATAR_RE = re.compile(r'xlink:href="(https://cdn\.fastcup\.net/avatars/users/[^"]+)"')
NICK_RE = re.compile(r'<span class="WMHXIo[^"]*">([^<]+)</span>')
PROFILE_RE = re.compile(r'href="(/id\d+)"')


def fetch_avatars():
    try:
        response = requests.get(MEMBERS_URL, headers=HEADERS, timeout=20)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"FASTCUP недоступен: {exc}") from exc

    html = response.text
    found = {}
    for block in re.split(r'<a class="psrAbh"', html)[1:]:
        avatar = AVATAR_RE.search(block)
        nickname = NICK_RE.search(block)
        profile = PROFILE_RE.search(block)
        if not (avatar and nickname):
            continue
        found[nickname.group(1).strip()] = {
            "avatar": avatar.group(1),
            "profile": "https://cs2.fastcup.net" + profile.group(1) if profile else None,
        }
    return found


def sync_avatars():
    avatars = fetch_avatars()
    updated = 0
    for player in Player.query.all():
        item = avatars.get(player.nickname)
        if not item:
            continue
        if player.avatar_url != item["avatar"]:
            player.avatar_url = item["avatar"]
            updated += 1
    db.session.commit()
    return updated, len(avatars)
