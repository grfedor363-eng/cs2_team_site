from flask import (
    Blueprint,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import func

from ..extensions import db
from ..forms import TacticForm
from ..models import FaceitStats, GameMap, Match, MatchStats, Player, Tactic, utcnow
from ..services.fastcup import TEAM_NAME

public_bp = Blueprint("public", __name__)


@public_bp.route("/")
def home():
    upcoming = (
        Match.query.filter(Match.status == "upcoming", Match.start_at >= utcnow())
        .order_by(Match.start_at)
        .all()
    )
    latest = (
        Match.query.filter(Match.status == "ended")
        .order_by(Match.start_at.desc())
        .limit(5)
        .all()
    )
    players = Player.query.filter_by(active=True).order_by(Player.sort_order, Player.id).all()
    stats = {p.id: FaceitStats.query.filter_by(player_id=p.id).first() for p in players}
    elo_values = [s.elo for s in stats.values() if s and s.elo]
    avg_elo = round(sum(elo_values) / len(elo_values)) if elo_values else None
    tactics_count = Tactic.query.count()
    return render_template(
        "home.html",
        title="Главная",
        next_match=upcoming[0] if upcoming else None,
        upcoming=upcoming,
        latest=latest,
        players=players,
        stats=stats,
        avg_elo=avg_elo,
        tactics_count=tactics_count,
    )


@public_bp.route("/matches")
def matches():
    upcoming = (
        Match.query.filter(Match.start_at >= utcnow(), Match.status != "ended")
        .order_by(Match.start_at)
        .all()
    )
    past = (
        Match.query.filter(
            (Match.start_at < utcnow()) | (Match.status == "ended")
        )
        .order_by(Match.start_at.desc())
        .all()
    )
    return render_template("matches.html", title="Матчи", upcoming=upcoming, past=past)


@public_bp.route("/matches/<int:id>")
def match_detail(id):
    match = Match.query.get_or_404(id)
    stats = MatchStats.query.filter_by(match_id=match.id).all()
    our_team = [item for item in stats if item.team == TEAM_NAME]
    other_team = [item for item in stats if item.team != TEAM_NAME]
    opponent = other_team[0].team if other_team else match.opponent
    return render_template(
        "matches/detail.html",
        title=f"Матч vs {match.opponent}",
        match=match,
        our_team=our_team,
        other_team=other_team,
        opponent=opponent,
    )


@public_bp.route("/roster")
def roster():
    players = Player.query.filter_by(active=True).order_by(Player.sort_order, Player.id).all()
    stats = {p.id: FaceitStats.query.filter_by(player_id=p.id).first() for p in players}
    return render_template("roster.html", title="Состав", players=players, stats=stats)


@public_bp.route("/stats")
def stats_page():
    players = Player.query.filter_by(active=True).order_by(Player.sort_order, Player.id).all()
    stats = {p.id: FaceitStats.query.filter_by(player_id=p.id).first() for p in players}
    rows = (
        db.session.query(
            MatchStats.nickname,
            func.count(MatchStats.id).label("matches"),
            func.sum(MatchStats.kills).label("kills"),
            func.sum(MatchStats.deaths).label("deaths"),
            func.sum(MatchStats.assists).label("assists"),
        )
        .filter(MatchStats.team == TEAM_NAME, MatchStats.deaths > 0)
        .group_by(MatchStats.nickname)
        .all()
    )
    fastcup_totals = {
        row.nickname: {
            "matches": row.matches,
            "kills": row.kills,
            "deaths": row.deaths,
            "assists": row.assists,
            "kd": round(row.kills / row.deaths, 2) if row.deaths else 0,
        }
        for row in rows
    }
    return render_template(
        "stats.html",
        title="Форма",
        players=players,
        stats=stats,
        fastcup_totals=fastcup_totals,
    )


@public_bp.route("/tactics")
@login_required
def tactics():
    map_id = request.args.get("map_id", type=int)
    side = request.args.get("side", type=str)
    query = Tactic.query
    if map_id:
        query = query.filter(Tactic.map_id == map_id)
    if side in ("CT", "T"):
        query = query.filter(Tactic.side == side)
    items = query.order_by(Tactic.map_id, Tactic.title).all()
    maps = GameMap.query.order_by(GameMap.name).all()
    return render_template(
        "tactics/list.html",
        title="Тактики",
        tactics=items,
        maps=maps,
        selected_map=map_id,
        selected_side=side,
    )


@public_bp.route("/tactics/new", methods=["GET", "POST"])
@login_required
def tactic_new():
    form = TacticForm()
    form.map_id.choices = [(m.id, m.name) for m in GameMap.query.order_by(GameMap.name)]
    if not form.map_id.choices:
        flash("Сначала добавьте карту в админке.", "warning")
        return redirect(url_for("public.tactics"))
    if form.validate_on_submit():
        tactic = Tactic(
            title=form.title.data.strip(),
            map_id=form.map_id.data,
            side=form.side.data,
            description=form.description.data,
            author=current_user.username,
        )
        tactic.set_shapes([])
        tactic.set_assignments([])
        from ..extensions import db

        db.session.add(tactic)
        db.session.commit()
        flash("Тактика создана — нарисуйте схему.", "success")
        return redirect(url_for("public.tactic_edit", id=tactic.id))
    return render_template("tactics/form.html", title="Новая тактика", form=form, tactic=None)


@public_bp.route("/tactics/<int:id>")
@login_required
def tactic_view(id):
    tactic = Tactic.query.get_or_404(id)
    players = Player.query.filter_by(active=True).order_by(Player.sort_order, Player.id).all()
    return render_template("tactics/view.html", title=tactic.title, tactic=tactic, players=players)


@public_bp.route("/tactics/<int:id>/edit")
@login_required
def tactic_edit(id):
    tactic = Tactic.query.get_or_404(id)
    players = Player.query.filter_by(active=True).order_by(Player.sort_order, Player.id).all()
    return render_template(
        "tactics/editor.html", title=f"Редактор: {tactic.title}", tactic=tactic, players=players
    )


@public_bp.route("/tactics/<int:id>/shapes", methods=["POST"])
@login_required
def tactic_shapes(id):
    tactic = Tactic.query.get_or_404(id)
    payload = request.get_json(silent=True) or {}
    shapes = payload.get("shapes")
    if not isinstance(shapes, list) or len(shapes) > 500:
        return jsonify(ok=False, error="Некорректные данные схемы"), 400
    for shape in shapes:
        if not isinstance(shape, dict):
            return jsonify(ok=False, error="Некорректная фигура"), 400

    assignments = payload.get("assignments", [])
    if not isinstance(assignments, list) or len(assignments) > 20:
        return jsonify(ok=False, error="Некорректный список заданий"), 400
    clean_assignments = []
    for item in assignments:
        if not isinstance(item, dict):
            return jsonify(ok=False, error="Некорректное задание"), 400
        clean_assignments.append(
            {
                "player": str(item.get("player") or "")[:80],
                "role": str(item.get("role") or "")[:40],
                "task": str(item.get("task") or "")[:600],
                "color": str(item.get("color") or "#ff6b35")[:20],
            }
        )

    from ..extensions import db

    tactic.set_shapes(shapes)
    tactic.set_assignments(clean_assignments)
    db.session.commit()
    return jsonify(ok=True)


@public_bp.route("/tactics/<int:id>/delete", methods=["POST"])
@login_required
def tactic_delete(id):
    tactic = Tactic.query.get_or_404(id)
    from ..extensions import db

    db.session.delete(tactic)
    db.session.commit()
    flash("Тактика удалена.", "info")
    return redirect(url_for("public.tactics"))
