from datetime import datetime
from pathlib import Path

from flask import current_app

from ..extensions import db
from ..models import FaceitStats, Player
from .avatars import sync_avatars
from .faceit import FaceitError, refresh_player
from .faceit_frontend import FaceitFrontendError, refresh_player_frontend
from .fastcup import FastcupError, sync_matches


def _log(lines):
    path = Path(current_app.root_path).parent / "instance" / "sync.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"\n=== {stamp} ===\n")
        handle.write("\n".join(lines) + "\n")
    return path


def _remember_faceit_error(player, message):
    record = FaceitStats.query.filter_by(player_id=player.id).first()
    if record is None:
        record = FaceitStats(player_id=player.id)
        db.session.add(record)
    record.last_error = str(message)[:500]
    db.session.commit()


def refresh_one_faceit(player):
    if current_app.config.get("FACEIT_API_KEY"):
        try:
            data = refresh_player(player)
            return data, "official-api"
        except FaceitError as exc:
            _remember_faceit_error(player, exc)
            raise

    try:
        data = refresh_player_frontend(player)
        return data, "frontend-api"
    except FaceitFrontendError as exc:
        _remember_faceit_error(player, exc)
        raise


def refresh_faceit_players():
    lines = []
    players = Player.query.filter_by(active=True).order_by(Player.sort_order, Player.id).all()
    for player in players:
        nickname = player.faceit_nickname or player.nickname
        try:
            data, source = refresh_one_faceit(player)
            lines.append(f"FACEIT {nickname}: ELO {data.get('elo')} ({source})")
        except (FaceitError, FaceitFrontendError) as exc:
            lines.append(f"FACEIT {nickname}: ОШИБКА — {exc}")
    return lines


def sync_all():
    lines = []

    try:
        count = sync_matches()
        lines.append(f"FASTCUP: загружено матчей — {count}")
    except FastcupError as exc:
        lines.append(f"FASTCUP: ОШИБКА — {exc}")

    try:
        updated, found = sync_avatars()
        lines.append(f"АВАТАРЫ: найдено {found}, обновлено {updated}")
    except RuntimeError as exc:
        lines.append(f"АВАТАРЫ: ОШИБКА — {exc}")

    lines.extend(refresh_faceit_players())

    _log(lines)
    return lines
