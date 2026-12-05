import pytest

from app import create_app
from app.extensions import db
from app.models import FaceitStats, GameMap, Match, MatchStats, Player, Tactic, User, utcnow
from config import TestConfig


@pytest.fixture
def app():
    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
        admin = User(username="tester", is_admin=True)
        admin.set_password("secret123")
        db.session.add(admin)
        teammate = User(username="teammate", is_admin=False)
        teammate.set_password("secret123")
        db.session.add(teammate)
        player = Player(nickname="player1", faceit_nickname="nick1", active=True, on_bench=True)
        db.session.add(player)
        for name in ("Mirage", "Inferno", "Nuke", "Ancient", "Anubis", "Dust2", "Train"):
            db.session.add(GameMap(name=name, slug=name.lower(), image_file="css/placeholder.svg"))
        db.session.flush()
        game_map = GameMap.query.filter_by(slug="mirage").first()
        tactic = Tactic(title="Test tactic", map_id=game_map.id, side="CT")
        tactic.set_shapes([])
        db.session.add(tactic)
        match = Match(
            opponent="RealEnemy",
            tournament="Fastcup",
            start_at=utcnow(),
            score="13:0",
            status="ended",
            map_pool="Mirage",
            fastcup_url="https://cs2.fastcup.net/matches/1",
        )
        db.session.add(match)
        db.session.flush()
        db.session.add(
            MatchStats(
                match_id=match.id,
                nickname="player1",
                team="puzotryasbI",
                kills=20,
                deaths=10,
                assists=5,
                rating=1000,
                map_name="Mirage",
            )
        )
        db.session.commit()
    yield application
    with application.app_context():
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def login(client):
    return client.post(
        "/login",
        data={"username": "tester", "password": "secret123"},
        follow_redirects=True,
    )


def test_public_pages(client):
    for path in ("/", "/matches", "/roster", "/stats", "/login"):
        assert client.get(path).status_code == 200, path


def test_any_logged_user_can_edit(client):
    client.post("/login", data={"username": "teammate", "password": "secret123"})
    assert client.get("/admin/").status_code == 200
    assert client.get("/admin/players").status_code == 200
    assert client.get("/tactics/1/edit").status_code == 200


def test_stats_refresh_all_button(client):
    login(client)
    assert "Обновить всё с FACEIT".encode() in client.get("/admin/stats").data


def test_stats_refresh_all_route(client, monkeypatch):
    from app.services import sync

    monkeypatch.setattr(sync, "refresh_faceit_players", lambda: ["FACEIT nick1: ELO 1234"])
    login(client)
    response = client.post("/admin/stats/refresh-all", follow_redirects=True)
    assert response.status_code == 200
    assert b"ELO 1234" in response.data


def test_bench_marking(client):
    login(client)
    admin = client.get("/admin/players")
    assert "На замене".encode() in admin.data
    roster = client.get("/roster")
    assert "на замене".encode() in roster.data


def test_theme_toggle(client):
    page = client.get("/").data
    assert b'id="themeToggle"' in page
    assert b'data-bs-theme' in page
    assert b"cs2-theme" in page


def test_base_strats(app, client):
    from app.services.base_strats import seed_base_strats

    with app.app_context():
        assert seed_base_strats() == 7
    login(client)
    page = client.get("/tactics").data
    assert "Mirage — быстрый A через short".encode() in page
    assert "puzotryasbI".encode() in client.get("/").data


def test_frontend_faceit_provider(app, monkeypatch):
    from app.services import faceit_frontend

    def fake_get(path):
        if "nicknames" in path:
            return {
                "payload": {
                    "id": "user-1",
                    "avatar": "https://example.com/a.jpg",
                    "games": {"cs2": {"faceit_elo": 2000, "skill_level": 9}},
                }
            }
        return {"payload": [{"game_skill": {"ranked_match_count": 42}}]}

    monkeypatch.setattr(faceit_frontend, "_get", fake_get)
    with app.app_context():
        player = Player.query.filter_by(nickname="player1").first()
        data = faceit_frontend.refresh_player_frontend(player)
        record = FaceitStats.query.filter_by(player_id=player.id).first()
        assert data["elo"] == 2000
        assert record.source == "frontend-api"
        assert record.matches == 42


def test_faceit_browser_elo_parser():
    from app.services.faceit_browser import parse_elo_from_text

    assert parse_elo_from_text("1,479\n461\n702,060") == 1479
    assert parse_elo_from_text("Some text\n2 015\nmore") == 2015
    assert parse_elo_from_text("nothing here") is None


def test_match_detail_and_stats(client):
    page = client.get("/matches/1")
    assert page.status_code == 200
    assert b"RealEnemy" in page.data
    assert b"20" in page.data
    stats = client.get("/stats")
    assert "Статистика в матчах FASTCUP".encode() in stats.data
    assert b"2.0" in stats.data


def test_tactics_require_login(client):
    assert client.get("/tactics").status_code == 302


def test_tactics_after_login(client):
    login(client)
    assert client.get("/tactics").status_code == 200
    assert client.get("/tactics/1").status_code == 200
    assert client.get("/tactics/1/edit").status_code == 200
    assert client.get("/tactics/new").status_code == 200


def test_admin_pages(client):
    login(client)
    for path in (
        "/admin/", "/admin/matches", "/admin/matches/new", "/admin/players",
        "/admin/players/new", "/admin/maps", "/admin/maps/new", "/admin/users",
        "/admin/users/new", "/admin/stats", "/admin/stats/1/edit", "/admin/password",
    ):
        assert client.get(path).status_code == 200, path


def test_save_shapes(client):
    login(client)
    response = client.post(
        "/tactics/1/shapes",
        json={
            "shapes": [{"type": "arrow", "x1": 1, "y1": 2, "x2": 3, "y2": 4, "color": "#fff", "width": 5}],
            "assignments": [
                {"player": "IGL", "role": "IGL", "task": "Держит мид и даёт колл", "color": "#ff6b35"}
            ],
        },
    )
    assert response.status_code == 200
    assert response.get_json()["ok"] is True
    view = client.get("/tactics/1")
    assert view.status_code == 200
    assert "Кто что делает".encode() in view.data
    assert "Держит мид".encode() in view.data


def test_create_match(client):
    login(client)
    response = client.post(
        "/admin/matches/new",
        data={
            "opponent": "Enemy",
            "tournament": "Fastcup Open",
            "start_at": "2030-01-01T18:00",
            "match_format": "BO3",
            "map_pool": "Mirage, Nuke",
            "fastcup_url": "https://fastcup.net/",
            "score": "",
            "status": "upcoming",
            "notes": "test",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Enemy" in client.get("/matches").data


def test_change_password(client):
    login(client)
    response = client.post(
        "/admin/password",
        data={
            "current_password": "secret123",
            "new_password": "newsecret456",
            "confirm_password": "newsecret456",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert client.post(
        "/login", data={"username": "tester", "password": "newsecret456"}
    ).status_code == 302


def test_manual_stats(client):
    login(client)
    response = client.post(
        "/admin/stats/1/edit",
        data={"elo": 2000, "kd": 1.15, "winrate": 62.5, "matches": 40, "form_letters": "WWLWL"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"2000" in client.get("/stats").data
