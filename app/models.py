import json
from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"


class Player(db.Model):
    __tablename__ = "players"

    id = db.Column(db.Integer, primary_key=True)
    nickname = db.Column(db.String(80), nullable=False)
    real_name = db.Column(db.String(120))
    role = db.Column(db.String(80))
    avatar_url = db.Column(db.String(500))
    faceit_nickname = db.Column(db.String(120))
    faceit_id = db.Column(db.String(64))
    steam_url = db.Column(db.String(500))
    active = db.Column(db.Boolean, default=True, nullable=False)
    on_bench = db.Column(db.Boolean, default=False, nullable=False)
    sort_order = db.Column(db.Integer, default=0, nullable=False)

    stats = db.relationship(
        "FaceitStats",
        back_populates="player",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        return f"<Player {self.nickname}>"


class Match(db.Model):
    __tablename__ = "matches"

    id = db.Column(db.Integer, primary_key=True)
    opponent = db.Column(db.String(120), nullable=False)
    tournament = db.Column(db.String(160))
    start_at = db.Column(db.DateTime, nullable=False)
    match_format = db.Column(db.String(16), default="BO3")
    map_pool = db.Column(db.String(255))
    fastcup_url = db.Column(db.String(500))
    score = db.Column(db.String(32))
    status = db.Column(db.String(20), default="upcoming", nullable=False)
    notes = db.Column(db.Text)

    @property
    def is_upcoming(self):
        return self.status == "upcoming" and self.start_at and self.start_at >= utcnow()

    def __repr__(self):
        return f"<Match vs {self.opponent}>"


class MatchStats(db.Model):
    __tablename__ = "match_stats"

    id = db.Column(db.Integer, primary_key=True)
    match_id = db.Column(
        db.Integer,
        db.ForeignKey("matches.id", ondelete="CASCADE"),
        nullable=False,
    )
    nickname = db.Column(db.String(120), nullable=False)
    team = db.Column(db.String(120))
    kills = db.Column(db.Integer, default=0)
    deaths = db.Column(db.Integer, default=0)
    assists = db.Column(db.Integer, default=0)
    rating = db.Column(db.Integer)
    map_name = db.Column(db.String(80))

    match = db.relationship("Match", backref=db.backref("player_stats", cascade="all, delete-orphan"))

    def __repr__(self):
        return f"<MatchStats {self.nickname} {self.kills}/{self.deaths}/{self.assists}>"


class GameMap(db.Model):
    __tablename__ = "game_maps"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False, unique=True)
    slug = db.Column(db.String(80), nullable=False, unique=True)
    image_file = db.Column(db.String(255))

    def __repr__(self):
        return f"<GameMap {self.name}>"


class Tactic(db.Model):
    __tablename__ = "tactics"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    map_id = db.Column(db.Integer, db.ForeignKey("game_maps.id"), nullable=False)
    side = db.Column(db.String(4), default="CT", nullable=False)
    description = db.Column(db.Text)
    author = db.Column(db.String(80))
    data = db.Column(db.Text, default="[]")
    assignments = db.Column(db.Text, default="[]")
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    game_map = db.relationship("GameMap", backref=db.backref("tactics", cascade="all, delete-orphan"))

    def get_shapes(self):
        try:
            value = json.loads(self.data or "[]")
            return value if isinstance(value, list) else []
        except (ValueError, TypeError):
            return []

    def set_shapes(self, shapes):
        self.data = json.dumps(shapes, ensure_ascii=False)

    def get_assignments(self):
        try:
            value = json.loads(self.assignments or "[]")
            return value if isinstance(value, list) else []
        except (ValueError, TypeError):
            return []

    def set_assignments(self, values):
        self.assignments = json.dumps(values, ensure_ascii=False)

    def __repr__(self):
        return f"<Tactic {self.title}>"


class FaceitStats(db.Model):
    __tablename__ = "faceit_stats"

    id = db.Column(db.Integer, primary_key=True)
    player_id = db.Column(
        db.Integer,
        db.ForeignKey("players.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    elo = db.Column(db.Integer)
    kd = db.Column(db.Float)
    winrate = db.Column(db.Float)
    matches = db.Column(db.Integer)
    recent = db.Column(db.Text, default="[]")
    avatar_url = db.Column(db.String(500))
    source = db.Column(db.String(20), default="manual")
    last_error = db.Column(db.String(500))
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    player = db.relationship("Player", back_populates="stats")

    def get_recent(self):
        try:
            value = json.loads(self.recent or "[]")
            return value if isinstance(value, list) else []
        except (ValueError, TypeError):
            return []

    def set_recent(self, values):
        self.recent = json.dumps(values, ensure_ascii=False)

    @property
    def form_letters(self):
        return "".join("W" if item.get("result") == "W" else "L" for item in self.get_recent())

    def __repr__(self):
        return f"<FaceitStats player_id={self.player_id}>"
