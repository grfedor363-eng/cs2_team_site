import uuid
from pathlib import Path

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from ..extensions import db
from ..forms import GameMapForm, MatchForm, PasswordForm, PlayerForm, StatsForm, UserForm
from ..models import FaceitStats, GameMap, Match, Player, Tactic, User, utcnow
from ..services.faceit import FaceitError

admin_bp = Blueprint("admin", __name__)

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".svg", ".webp"}


def admin_required(view):
    """Любой вошедший пользователь может менять данные команды."""
    return login_required(view)


def save_map_image(file_storage):
    if not file_storage or not file_storage.filename:
        return None
    extension = Path(secure_filename(file_storage.filename)).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        flash("Разрешены PNG, JPG, WEBP и SVG.", "warning")
        return None
    filename = f"map_{uuid.uuid4().hex[:12]}{extension}"
    folder = Path(current_app.config["UPLOAD_FOLDER"])
    folder.mkdir(parents=True, exist_ok=True)
    file_storage.save(folder / filename)
    return f"maps/{filename}"


@admin_bp.route("/")
@admin_required
def dashboard():
    return render_template(
        "admin/dashboard.html",
        title="Админка",
        matches=Match.query.count(),
        players=Player.query.count(),
        maps=GameMap.query.count(),
        tactics=Tactic.query.count(),
        users=User.query.count(),
    )


@admin_bp.route("/matches")
@admin_required
def matches():
    items = Match.query.order_by(Match.start_at.desc()).all()
    return render_template("admin/matches.html", title="Матчи", items=items)


@admin_bp.route("/matches/new", methods=["GET", "POST"])
@admin_bp.route("/matches/<int:id>/edit", methods=["GET", "POST"])
@admin_required
def match_form(id=None):
    item = Match.query.get_or_404(id) if id else Match()
    form = MatchForm(obj=item)
    if form.validate_on_submit():
        form.populate_obj(item)
        if not item.map_pool:
            item.map_pool = None
        db.session.add(item)
        db.session.commit()
        flash("Матч сохранён.", "success")
        return redirect(url_for("admin.matches"))
    return render_template("admin/form.html", title="Матч", form=form, back=url_for("admin.matches"))


@admin_bp.route("/matches/<int:id>/delete", methods=["POST"])
@admin_required
def match_delete(id):
    db.session.delete(Match.query.get_or_404(id))
    db.session.commit()
    flash("Матч удалён.", "info")
    return redirect(url_for("admin.matches"))


@admin_bp.route("/players")
@admin_required
def players():
    items = Player.query.order_by(Player.sort_order, Player.id).all()
    return render_template("admin/players.html", title="Состав", items=items)


@admin_bp.route("/players/new", methods=["GET", "POST"])
@admin_bp.route("/players/<int:id>/edit", methods=["GET", "POST"])
@admin_required
def player_form(id=None):
    item = Player.query.get_or_404(id) if id else Player(active=True, sort_order=0)
    form = PlayerForm(obj=item)
    if form.validate_on_submit():
        form.populate_obj(item)
        db.session.add(item)
        db.session.commit()
        flash("Игрок сохранён.", "success")
        return redirect(url_for("admin.players"))
    return render_template("admin/form.html", title="Игрок", form=form, back=url_for("admin.players"))


@admin_bp.route("/players/<int:id>/delete", methods=["POST"])
@admin_required
def player_delete(id):
    db.session.delete(Player.query.get_or_404(id))
    db.session.commit()
    flash("Игрок удалён.", "info")
    return redirect(url_for("admin.players"))


@admin_bp.route("/maps")
@admin_required
def maps():
    items = GameMap.query.order_by(GameMap.name).all()
    return render_template("admin/maps.html", title="Карты", items=items)


@admin_bp.route("/maps/new", methods=["GET", "POST"])
@admin_bp.route("/maps/<int:id>/edit", methods=["GET", "POST"])
@admin_required
def map_form(id=None):
    item = GameMap.query.get_or_404(id) if id else GameMap()
    form = GameMapForm(obj=item)
    if form.validate_on_submit():
        form.slug.data = form.slug.data.strip()
        existing = GameMap.query.filter_by(slug=form.slug.data).first()
        if existing and (id is None or existing.id != id):
            flash("Карта с таким слагом уже существует.", "warning")
            return render_template(
                "admin/form.html", title="Карта", form=form, back=url_for("admin.maps")
            )
        form.populate_obj(item)
        uploaded = save_map_image(form.image.data)
        if uploaded:
            item.image_file = uploaded
        db.session.add(item)
        db.session.commit()
        flash("Карта сохранена.", "success")
        return redirect(url_for("admin.maps"))
    return render_template("admin/form.html", title="Карта", form=form, back=url_for("admin.maps"))


@admin_bp.route("/maps/<int:id>/delete", methods=["POST"])
@admin_required
def map_delete(id):
    db.session.delete(GameMap.query.get_or_404(id))
    db.session.commit()
    flash("Карта удалена.", "info")
    return redirect(url_for("admin.maps"))


@admin_bp.route("/users")
@admin_required
def users():
    items = User.query.order_by(User.username).all()
    return render_template("admin/users.html", title="Пользователи", items=items)


@admin_bp.route("/users/new", methods=["GET", "POST"])
@admin_required
def user_new():
    form = UserForm()
    if form.validate_on_submit():
        user = User(username=form.username.data.strip(), is_admin=True)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash("Пользователь создан.", "success")
        return redirect(url_for("admin.users"))
    return render_template("admin/form.html", title="Пользователь", form=form, back=url_for("admin.users"))


@admin_bp.route("/users/<int:id>/toggle", methods=["POST"])
@admin_required
def user_toggle(id):
    user = User.query.get_or_404(id)
    if user.id == current_user.id:
        flash("Нельзя изменить свои права.", "warning")
    else:
        user.is_admin = not user.is_admin
        db.session.commit()
        flash("Права обновлены.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:id>/delete", methods=["POST"])
@admin_required
def user_delete(id):
    user = User.query.get_or_404(id)
    if user.id == current_user.id:
        flash("Нельзя удалить себя.", "warning")
    else:
        db.session.delete(user)
        db.session.commit()
        flash("Пользователь удалён.", "info")
    return redirect(url_for("admin.users"))


@admin_bp.route("/password", methods=["GET", "POST"])
@admin_required
def password():
    form = PasswordForm()
    if form.validate_on_submit():
        if not current_user.check_password(form.current_password.data):
            flash("Текущий пароль неверен.", "danger")
        else:
            current_user.set_password(form.new_password.data)
            db.session.commit()
            flash("Пароль изменён.", "success")
            return redirect(url_for("admin.dashboard"))
    return render_template("admin/password.html", title="Смена пароля", form=form)


@admin_bp.route("/stats")
@admin_required
def stats():
    players = Player.query.order_by(Player.sort_order, Player.id).all()
    records = {p.id: FaceitStats.query.filter_by(player_id=p.id).first() for p in players}
    return render_template("admin/stats.html", title="FACEIT", players=players, records=records)


@admin_bp.route("/stats/refresh-all", methods=["POST"])
@admin_required
def stats_refresh_all():
    from ..services.sync import refresh_faceit_players

    lines = refresh_faceit_players()
    updated = sum(1 for line in lines if "ELO" in line)
    total = Player.query.filter_by(active=True).count()
    flash(f"FACEIT: обновлено ELO у {updated} из {total} игроков.", "success" if updated else "warning")
    for line in lines:
        flash(line, "info")
    return redirect(url_for("admin.stats"))


@admin_bp.route("/stats/<int:id>/refresh", methods=["POST"])
@admin_required
def stats_refresh(id):
    from ..services.faceit_frontend import FaceitFrontendError
    from ..services.sync import refresh_one_faceit

    player = Player.query.get_or_404(id)
    try:
        data, source = refresh_one_faceit(player)
    except (FaceitError, FaceitFrontendError) as exc:
        flash(f"{player.nickname}: {exc}", "warning")
    else:
        flash(f"{player.nickname}: ELO {data.get('elo')} обновлён ({source}).", "success")
    return redirect(url_for("admin.stats"))


@admin_bp.route("/stats/<int:id>/edit", methods=["GET", "POST"])
@admin_required
def stats_edit(id):
    player = Player.query.get_or_404(id)
    record = FaceitStats.query.filter_by(player_id=player.id).first()
    if record is None:
        record = FaceitStats(player_id=player.id)
        db.session.add(record)
    form = StatsForm(obj=record)
    if form.validate_on_submit():
        record.elo = form.elo.data
        record.kd = form.kd.data
        record.winrate = form.winrate.data
        record.matches = form.matches.data
        letters = (form.form_letters.data or "").upper().replace(" ", "")
        record.set_recent([{"result": "W" if ch == "W" else "L"} for ch in letters if ch in "WL"])
        record.source = "manual"
        record.last_error = None
        record.updated_at = utcnow()
        db.session.commit()
        flash("Показатели сохранены вручную.", "success")
        return redirect(url_for("admin.stats"))
    if not form.form_letters.data and record.get_recent():
        form.form_letters.data = record.form_letters
    return render_template(
        "admin/form.html",
        title=f"Статистика: {player.nickname}",
        form=form,
        back=url_for("admin.stats"),
    )
