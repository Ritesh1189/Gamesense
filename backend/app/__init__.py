import click
from flask import Flask, jsonify
from flask_cors import CORS

from config import Config
from .extensions import bcrypt, db, jwt, limiter, migrate


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    bcrypt.init_app(app)
    limiter.init_app(app)
    CORS(app, origins=app.config["CORS_ORIGINS"])

    from . import models  # noqa: F401  (register tables)
    from .authentication import guards  # noqa: F401  (register blocklist loader)
    from .authentication.routes import bp as auth_bp
    from .routes.admin import bp as admin_bp
    from .routes.analytics import bp as analytics_bp
    from .routes.newsroom import bp as newsroom_bp
    from .routes.reports import bp as reports_bp
    from .routes.games import bp as games_bp
    from .routes.students import bp as students_bp
    from .routes.teachers import bp as teachers_bp
    for bp in (auth_bp, admin_bp, students_bp, games_bp, analytics_bp, newsroom_bp, reports_bp, teachers_bp):
        app.register_blueprint(bp)

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    @jwt.unauthorized_loader
    def _no_token(reason):
        return jsonify(error="authentication required"), 401

    @jwt.invalid_token_loader
    def _bad_token(reason):
        return jsonify(error="invalid token"), 401

    @jwt.expired_token_loader
    def _expired(_h, _p):
        return jsonify(error="token expired"), 401

    @jwt.revoked_token_loader
    def _revoked(_h, _p):
        return jsonify(error="token revoked"), 401

    @app.cli.command("seed-games")
    def seed_games_cmd():
        from .services.seed_games import seed_games
        seed_games()
        click.echo("games and levels seeded")

    @app.cli.command("seed-scoring")
    def seed_scoring_cmd():
        from .services.seed_scoring import seed_scoring
        seed_scoring()
        click.echo("skills and professions seeded")

    @app.cli.command("rescore-all")
    def rescore_all_cmd():
        from .models import Student
        from .scoring.engine import rescore_student
        for s in Student.query.all():
            rescore_student(s.id)
        click.echo("all students rescored")

    @app.cli.command("create-admin")
    @click.argument("username")
    @click.argument("email")
    @click.password_option()
    def create_admin(username, email, password):
        from .models import AdminUser
        db.session.add(AdminUser(username=username, email=email,
                                 password_hash=bcrypt.generate_password_hash(password).decode()))
        db.session.commit()
        click.echo(f"admin {username} created")

    return app
