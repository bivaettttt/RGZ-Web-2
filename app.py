import os
from flask import Flask, render_template, redirect, url_for
from flask_login import LoginManager, current_user
from models import db, User
from rgz import rgz, seed_users_if_needed

def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "super-secret-key-2025")
    db_path = os.path.join(os.path.dirname(__file__), "rgz.sqlite3")
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        return User.query.get(int(user_id))

    @app.get("/")
    def index():
        return redirect(url_for("login_page"))

    @app.get("/login")
    def login_page():
        if current_user.is_authenticated:
            return redirect(url_for("vacations"))
        return render_template("login.html")

    @app.get("/register")
    def register_page():
        if current_user.is_authenticated:
            return redirect(url_for("vacations"))
        return render_template("register.html")

    @app.get("/vacations")
    def vacations():
        if not current_user.is_authenticated:
            return redirect(url_for("login_page"))
        return render_template("vacations.html")

    app.register_blueprint(rgz)

    with app.app_context():
        db.create_all()
        seed_users_if_needed()

    return app