from datetime import timedelta

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import click
from flask import current_app
from sqlalchemy import text

from .extensions import db
from .models import FaceitStats, GameMap, Match, Player, Tactic, User, utcnow


def register_commands(app):
    @app.cli.command("init-db")
    def init_db():
        db.create_all()
        columns = [row[1] for row in db.session.execute(text("PRAGMA table_info(tactics)"))]
        if "assignments" not in columns:
            db.session.execute(
                text("ALTER TABLE tactics ADD COLUMN assignments TEXT DEFAULT '[]'")
            )
            db.session.commit()
        player_columns = [row[1] for row in db.session.execute(text("PRAGMA table_info(players)"))]
        if "on_bench" not in player_columns:
            db.session.execute(
                text("ALTER TABLE players ADD COLUMN on_bench BOOLEAN DEFAULT 0 NOT NULL")
            )
            db.session.commit()
        click.echo("База данных создана.")

    @app.cli.command("network")
    def network_urls():
        ips = set()
        try:
            for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                ip = info[4][0]
                if not ip.startswith("127."):
                    ips.add(ip)
        except socket.gaierror:
            pass
        try:
            probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            probe.connect(("8.8.8.8", 80))
            ips.add(probe.getsockname()[0])
            probe.close()
        except OSError:
            pass

        port = app.config.get("PORT", 5000)
        click.echo(f"HOST={app.config.get('HOST')} PORT={port}")
        click.echo(f"Локально: http://127.0.0.1:{port}")
        for ip in sorted(ips):
            click.echo(f"С другого компьютера: http://{ip}:{port}")

    @app.cli.command("tunnel")
    @click.option("--port", default=None, type=int, help="Порт локального сайта")
    @click.option(
        "--provider",
        type=click.Choice(["auto", "cloudflare", "ngrok"]),
        default="auto",
        help="Провайдер туннеля",
    )
    @click.option("--domain", default=None, help="Ваш постоянный домен ngrok")
    @click.option("--token", default=None, help="ngrok authtoken (или NGROK_AUTHTOKEN в .env)")
    def tunnel(port, provider, domain, token):
        import requests

        from .services import tunnel as tunnel_service
        from .services.permalink import PermalinkError, update_permalink

        port = port or app.config.get("PORT", 5000)
        root = Path(__file__).resolve().parent.parent
        server = None
        try:
            requests.get(f"http://127.0.0.1:{port}/", timeout=3)
        except requests.RequestException:
            click.echo("Локальный сайт не запущен — поднимаю его сам...")
            server = subprocess.Popen(
                [sys.executable, str(root / "app.py")],
                cwd=str(root),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
            )
            for _ in range(30):
                time.sleep(0.5)
                try:
                    requests.get(f"http://127.0.0.1:{port}/", timeout=1)
                    break
                except requests.RequestException:
                    continue
            else:
                click.echo("Не удалось запустить сайт локально.")
                if server:
                    server.terminate()
                return

        def stop_server():
            if server:
                server.terminate()

        if provider == "auto":
            provider = "ngrok" if (token or os.environ.get("NGROK_AUTHTOKEN")) else "cloudflare"

        if provider == "ngrok":
            ngrok_token = token or os.environ.get("NGROK_AUTHTOKEN")
            if not ngrok_token:
                click.echo(
                    "Для постоянной ссылки нужен бесплатный ngrok authtoken:\n"
                    "  1) зарегистрируйтесь https://dashboard.ngrok.com/signup\n"
                    "  2) скопируйте токен из https://dashboard.ngrok.com/get-started/your-authtoken\n"
                    "  3) задайте NGROK_AUTHTOKEN в .env (и NGROK_DOMAIN для постоянного адреса)"
                )
                stop_server()
                return
            try:
                click.echo("Проверяю ngrok...")
                executable = tunnel_service.ensure_ngrok(root)
                tunnel_service.configure_ngrok(executable, ngrok_token)
            except (requests.RequestException, RuntimeError, subprocess.SubprocessError) as exc:
                click.echo(f"Ошибка ngrok: {exc}")
                click.echo(
                    "Если не скачался архив, скачайте ngrok вручную https://ngrok.com/download "
                    "и положите ngrok.exe в папку bin\\ рядом с проектом, затем повторите команду."
                )
                stop_server()
                return
            url_re = tunnel_service.NGROK_RE
            process = tunnel_service.run_ngrok(
                executable, port, domain or os.environ.get("NGROK_DOMAIN")
            )
            permanent = bool(domain or os.environ.get("NGROK_DOMAIN"))
        else:
            try:
                click.echo("Скачиваю/проверяю cloudflared (первый раз может занять минуту)...")
                executable = tunnel_service.ensure_binary(root)
            except requests.RequestException as exc:
                click.echo(f"Не удалось скачать cloudflared: {exc}")
                stop_server()
                return
            url_re = tunnel_service.TUNNEL_RE
            process = tunnel_service.run_tunnel(executable, port)
            permanent = False

        click.echo("Туннель поднимается... не закрывайте это окно.")
        announced = False
        try:
            for line in process.stdout:
                click.echo(line, nl=False)
                match = url_re.search(line)
                if match and not announced:
                    announced = True
                    click.echo("\n" + "=" * 60)
                    click.echo(f"PUBLIC URL: {match.group(0)}")
                    try:
                        permanent_url, updated = update_permalink(root, match.group(0))
                        if updated:
                            click.echo(f"PERMANENT LINK: {permanent_url}")
                            click.echo("Кидайте эту ссылку команде — она обновляется сама.")
                        else:
                            click.echo(f"PERMANENT LINK (не обновлён): {permanent_url}")
                    except PermalinkError as exc:
                        click.echo(f"Постоянную ссылку не удалось обновить: {exc}")
                    click.echo("=" * 60 + "\n")
        except KeyboardInterrupt:
            pass
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except Exception:
                process.kill()
            stop_server()

    @app.cli.command("install-autostart")
    def install_autostart():
        project = Path(__file__).resolve().parent.parent
        startup = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        target = startup / "cs2_team_site.vbs"
        command = f'"{sys.executable}" "{project / "app.py"}" tunnel'
        script = 'CreateObject("WScript.Shell").Run "' + command.replace('"', '""') + '", 0, False'
        target.write_text(script, encoding="utf-8")
        click.echo(f"Автозапуск установлен: {target}")
        click.echo("После входа в Windows сайт и туннель поднимутся сами.")

    @app.cli.command("uninstall-autostart")
    def uninstall_autostart():
        startup = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        target = startup / "cs2_team_site.vbs"
        if target.exists():
            target.unlink()
            click.echo("Автозапуск удалён.")
        else:
            click.echo("Автозапуск не был установлен.")

    @app.cli.command("sync-all")
    def sync_all_command():
        from .services.sync import sync_all

        for line in sync_all():
            click.echo(line)

    @app.cli.command("sync-avatars")
    def sync_avatars_command():
        from .services.avatars import sync_avatars

        updated, found = sync_avatars()
        click.echo(f"Аватаров найдено: {found}, обновлено: {updated}.")

    @app.cli.command("install-scheduler")
    def install_scheduler():
        project = Path(__file__).resolve().parent.parent
        script_path = project / "bin" / "sync_all.vbs"
        script_path.parent.mkdir(parents=True, exist_ok=True)
        command = f'"{sys.executable}" "{project / "app.py"}" sync-all'
        escaped_command = command.replace('"', '""')
        script = (
            'Set sh = CreateObject("WScript.Shell")\n'
            f'sh.CurrentDirectory = "{project}"\n'
            f'sh.Run "{escaped_command}", 0, False\n'
        )
        script_path.write_text(script, encoding="utf-8")

        task_name = "CS2 Team Site Sync"
        result = subprocess.run(
            [
                "schtasks",
                "/Create",
                "/SC",
                "HOURLY",
                "/MO",
                "1",
                "/TN",
                task_name,
                "/TR",
                f'wscript.exe "{script_path}"',
                "/F",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode != 0:
            click.echo(f"Не удалось создать задание: {(result.stderr or result.stdout).strip()}")
            return
        click.echo("Ежечасная синхронизация установлена.")
        click.echo(f"Задание Windows: {task_name}")
        click.echo("Лог: instance\\sync.log")

    @app.cli.command("uninstall-scheduler")
    def uninstall_scheduler():
        result = subprocess.run(
            ["schtasks", "/Delete", "/TN", "CS2 Team Site Sync", "/F"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode != 0:
            click.echo(f"Не удалось удалить задание: {(result.stderr or result.stdout).strip()}")
        else:
            click.echo("Ежечасная синхронизация удалена.")

    @app.cli.command("create-admin")
    @click.option("--username", prompt="Логин", default="admin")
    @click.option("--password", prompt="Пароль", hide_input=True, confirmation_prompt=True)
    def create_admin(username, password):
        if User.query.filter_by(username=username).first():
            click.echo("Такой пользователь уже существует.")
            return
        user = User(username=username, is_admin=True)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Администратор {username} создан.")

    @app.cli.command("seed-demo")
    def seed_demo():
        if Player.query.count():
            click.echo("Демо-данные уже есть (в базе есть игроки).")
            return

        map_names = ["Mirage", "Inferno", "Nuke", "Ancient", "Anubis", "Dust2", "Train"]
        from .services.map_images import ensure_map_image

        for name in map_names:
            slug = name.lower()
            if not GameMap.query.filter_by(slug=slug).first():
                image = ensure_map_image(slug, name, current_app.config["UPLOAD_FOLDER"])
                db.session.add(GameMap(name=name, slug=slug, image_file=image))

        demo_players = [
            ("kapitan", "Иван", "IGL", "s1mple"),
            ("sniper", "Пётр", "AWP", "m0NESY"),
            ("entry", "Артём", "Entry", "donk"),
            ("support", "Кирилл", "Support", "b1t"),
            ("lurker", "Максим", "Lurker", "frozen"),
        ]
        for index, (nickname, real_name, role, faceit) in enumerate(demo_players, start=1):
            db.session.add(
                Player(
                    nickname=nickname,
                    real_name=real_name,
                    role=role,
                    faceit_nickname=faceit,
                    sort_order=index,
                )
            )
        db.session.flush()

        db.session.add(
            Match(
                opponent="Demo Team",
                tournament="Fastcup Open",
                start_at=utcnow() + timedelta(days=3, hours=2),
                match_format="BO3",
                map_pool="Mirage, Inferno, Nuke",
                fastcup_url="https://fastcup.net/",
                status="upcoming",
                notes="Демо-матч. Замените в админке.",
            )
        )
        db.session.add(
            Match(
                opponent="Old Team",
                tournament="Fastcup Cup",
                start_at=utcnow() - timedelta(days=5),
                match_format="BO3",
                score="2:1",
                status="ended",
            )
        )

        mirage = GameMap.query.filter_by(slug="mirage").first()
        if mirage:
            tactic = Tactic(
                title="Демо: быстрый выход на A",
                map_id=mirage.id,
                side="T",
                description="Пример тактики. Нарисуйте свою схему в редакторе.",
                author="demo",
            )
            tactic.set_shapes(
                [
                    {"type": "rect", "x1": 100, "y1": 700, "x2": 300, "y2": 900, "color": "#38bdf8", "width": 3},
                    {"type": "arrow", "x1": 180, "y1": 780, "x2": 760, "y2": 260, "color": "#ff6b35", "width": 7},
                    {"type": "smoke", "x1": 780, "y1": 240, "r": 65, "color": "#9ca3af", "width": 2},
                    {"type": "text", "x1": 120, "y1": 660, "text": "SPAWN", "size": 38, "color": "#ffffff", "width": 2},
                ]
            )
            tactic.set_assignments(
                [
                    {"player": "kapitan", "role": "IGL", "task": "Коллит тайминг и удерживает мид, даёт колл на выход.", "color": "#ff6b35"},
                    {"player": "support", "role": "Support", "task": "Ставит дым на короткую и флеш под выход на A.", "color": "#38bdf8"},
                    {"player": "entry", "role": "Entry", "task": "Первым заходит на площадку, добивает информацию.", "color": "#22c55e"},
                ]
            )
            db.session.add(tactic)
        db.session.commit()
        click.echo("Демо-данные добавлены.")

    @app.cli.command("sync-fastcup")
    @click.option("--match", "extra_ids", multiple=True, help="Дополнительный ID матча FASTCUP")
    def sync_fastcup(extra_ids):
        from .services.fastcup import FastcupError, sync_matches

        try:
            count = sync_matches(extra_ids)
        except FastcupError as exc:
            click.echo(f"ОШИБКА: {exc}")
            return
        click.echo(f"Матчей FASTCUP загружено: {count}.")

    @app.cli.command("seed-strats")
    def seed_strats():
        from .services.base_strats import seed_base_strats

        count = seed_base_strats()
        click.echo(f"Базовых страт добавлено/обновлено: {count}.")

    @app.cli.command("update-maps")
    def update_maps():
        from .services.map_images import RADARS, download_radar

        folder = current_app.config["UPLOAD_FOLDER"]
        for slug in RADARS:
            image = download_radar(slug, folder)
            if not image:
                click.echo(f"{slug}: не удалось скачать радар")
                continue
            game_map = GameMap.query.filter_by(slug=slug).first()
            if game_map:
                game_map.image_file = image
                click.echo(f"{slug}: обновлён {image}")
        db.session.commit()

    @app.cli.command("update-faceit")
    def update_faceit():
        from .services.sync import refresh_faceit_players

        for line in refresh_faceit_players():
            click.echo(line)

    @app.cli.command("update-faceit-browser")
    @click.option("--headless", is_flag=True, help="Запустить браузер без окна")
    @click.option("--attempts", default=3, show_default=True, type=int)
    @click.option("--player", "only_player", default=None, help="Только один ник")
    def update_faceit_browser(headless, attempts, only_player):
        from .services.faceit import _store
        from .services.faceit_browser import BrowserFaceitError, fetch_profiles

        players = Player.query.filter_by(active=True).all()
        if only_player:
            needle = only_player.lower()
            players = [
                player for player in players
                if needle in (player.faceit_nickname or player.nickname).lower()
            ]
        if not players:
            click.echo("Игроки не найдены.")
            return

        nicknames = [(player.faceit_nickname or player.nickname) for player in players]
        try:
            results = fetch_profiles(nicknames, headless=headless, attempts=attempts)
        except BrowserFaceitError as exc:
            click.echo(f"ОШИБКА: {exc}")
            return

        for player in players:
            nickname = player.faceit_nickname or player.nickname
            data = results.get(nickname, {})
            if "error" in data:
                click.echo(f"{nickname}: ОШИБКА {data['error']}")
                continue
            _store(player, data["elo"], None, None, None, [], None, "browser")
            click.echo(f"{nickname}: ELO {data['elo']} (browser)")
