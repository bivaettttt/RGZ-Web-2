import re
from datetime import date
from flask import Blueprint, request, jsonify
from flask_login import login_user, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash

from models import db, User, VacationWeek

rgz = Blueprint("rgz", __name__)

LOGIN_RE = re.compile(r"^[A-Za-z0-9._-]{3,30}$")
PASS_RE  = re.compile(r"^[A-Za-z0-9._-]{6,64}$")

def jsonrpc_error(_id, code, message):
    return jsonify({"jsonrpc": "2.0", "id": _id, "error": {"code": code, "message": message}})

def jsonrpc_result(_id, result):
    return jsonify({"jsonrpc": "2.0", "id": _id, "result": result})

def weeks_in_year(y: int) -> int:
    return date(y, 12, 28).isocalendar()[1]

def iso_week_dates(y: int, w: int):
    start = date.fromisocalendar(y, w, 1)
    end = date.fromisocalendar(y, w, 7)
    # Формат ДД.ММ.ГГГГ
    return start.strftime("%d.%m.%Y"), end.strftime("%d.%m.%Y")

def seed_users_if_needed():
    # Требование: не менее 100 сотрудников
    cnt = User.query.count()
    if cnt >= 100:
        return

    start_idx = cnt + 1
    for i in range(start_idx, 101):
        u = User(
            full_name=f"Сотрудник {i:03d}",
            login=f"user{i:03d}",
            password_hash=generate_password_hash("Password_123")
        )
        db.session.add(u)

    db.session.commit()

@rgz.route("/api/jsonrpc", methods=["POST"])
def api_jsonrpc():
    seed_users_if_needed()

    data = request.get_json(silent=True) or {}
    _id = data.get("id")
    method = data.get("method")
    params = data.get("params") or {}

    try:
        # ---------- AUTH ----------
        if method == "auth.register":
            full_name = (params.get("full_name") or "").strip()
            login = (params.get("login") or "").strip()
            password = params.get("password") or ""

            if not full_name:
                return jsonrpc_error(_id, -32001, "Имя не должно быть пустым")
            if not LOGIN_RE.match(login):
                return jsonrpc_error(_id, -32002, "Логин: латиница/цифры/._- (3..30)")
            if not PASS_RE.match(password):
                return jsonrpc_error(_id, -32003, "Пароль: латиница/цифры/._- (6..64)")
            if User.query.filter_by(login=login).first():
                return jsonrpc_error(_id, -32004, "Логин уже занят")

            u = User(
                full_name=full_name,
                login=login,
                password_hash=generate_password_hash(password)  # хеш с солью
            )
            db.session.add(u)
            db.session.commit()

            login_user(u)
            return jsonrpc_result(_id, {"ok": True})

        if method == "auth.login":
            login = (params.get("login") or "").strip()
            password = params.get("password") or ""

            u = User.query.filter_by(login=login).first()
            if not u or not check_password_hash(u.password_hash, password):
                return jsonrpc_error(_id, -32010, "Неверный логин или пароль")

            login_user(u)
            return jsonrpc_result(_id, {"ok": True})

        if method == "auth.logout":
            logout_user()
            return jsonrpc_result(_id, {"ok": True})

        if method == "auth.delete_account":
            if not current_user.is_authenticated:
                return jsonrpc_error(_id, -32011, "Требуется авторизация")

            VacationWeek.query.filter_by(user_id=current_user.id).delete()
            uid = current_user.id
            logout_user()
            User.query.filter_by(id=uid).delete()

            db.session.commit()
            return jsonrpc_result(_id, {"ok": True})

        # ---------- WEEKS ----------
        if method == "weeks.get":
            if not current_user.is_authenticated:
                return jsonrpc_error(_id, -32011, "Требуется авторизация")

            year = int(params.get("year") or date.today().year)
            total = weeks_in_year(year)

            rows = VacationWeek.query.filter_by(year=year).all()
            occupied = {r.week: r for r in rows}
            my_weeks = {r.week for r in rows if r.user_id == current_user.id}

            weeks = []
            for w in range(1, total + 1):
                start, end = iso_week_dates(year, w)
                occ = occupied.get(w)

                weeks.append({
                    "week": w,
                    "start": start,
                    "end": end,
                    "status": "free" if not occ else ("mine" if occ.user_id == current_user.id else "busy"),
                    "owner_name": None if not occ else occ.user.full_name
                })

            return jsonrpc_result(_id, {
                "year": year,
                "weeks": weeks,
                "mine_count": len(my_weeks),
                "mine_need": max(0, 4 - len(my_weeks)),
                "readonly": (year < date.today().year),
                "user_full_name": current_user.full_name
            })

        if method == "weeks.toggle":
            if not current_user.is_authenticated:
                return jsonrpc_error(_id, -32011, "Требуется авторизация")

            year = int(params.get("year"))
            week = int(params.get("week"))

            if year < date.today().year:
                return jsonrpc_error(_id, -32020, "Прошлый год: правки запрещены")

            total = weeks_in_year(year)
            if week < 1 or week > total:
                return jsonrpc_error(_id, -32021, "Некорректный номер недели")

            existing = VacationWeek.query.filter_by(year=year, week=week).first()

            if existing:
                if existing.user_id != current_user.id:
                    return jsonrpc_error(_id, -32022, "Неделя уже занята другим пользователем")
                db.session.delete(existing)
                db.session.commit()
                return jsonrpc_result(_id, {"ok": True, "action": "removed"})

            my_count = VacationWeek.query.filter_by(year=year, user_id=current_user.id).count()
            if my_count >= 4:
                return jsonrpc_error(_id, -32023, "Нельзя выбрать более 4 недель")

            db.session.add(VacationWeek(year=year, week=week, user_id=current_user.id))
            db.session.commit()
            return jsonrpc_result(_id, {"ok": True, "action": "added"})

        return jsonrpc_error(_id, -32601, "Method not found")

    except Exception as e:
        db.session.rollback()
        return jsonrpc_error(_id, -32099, f"Server error: {e}")