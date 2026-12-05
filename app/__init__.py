from flask import Flask, render_template

from config import Config
from .extensions import csrf, db, login_manager
from .models import User, utcnow
from .routes import admin_bp, auth_bp, public_bp


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message = "Войдите, чтобы открыть тактики команды."
    login_manager.login_message_category = "warning"

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    @app.context_processor
    def inject_common():
        return {
            "team_name": app.config.get("TEAM_NAME", "CS2 TEAM"),
            "fastcup_team_url": app.config.get("FASTCUP_TEAM_URL", ""),
            "now": utcnow(),
        }

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    app.register_blueprint(auth_bp)
    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")

    from .cli import register_commands

    register_commands(app)

    return app
