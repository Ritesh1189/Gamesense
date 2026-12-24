from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt, jwt_required

from ..extensions import bcrypt, db, limiter
from ..models import AdminUser, Student, Teacher, TokenBlocklist

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

# Verified against when the account does not exist so response time doesn't reveal valid IDs.
_DUMMY_HASH = bcrypt.generate_password_hash("dummy-password-1").decode()


def _login(model, id_field: str, body_field: str, role: str, redirect: str):
    data = request.get_json(silent=True) or {}
    ident, password = data.get(body_field), data.get("password")
    if not isinstance(ident, str) or not isinstance(password, str) or not ident or not password:
        return jsonify(error="validation", errors={body_field: "required", "password": "required"}), 400
    user = model.query.filter_by(**{id_field: ident.strip()}).first()
    ok = bcrypt.check_password_hash(user.password_hash if user else _DUMMY_HASH, password)
    if not user or not ok:
        return jsonify(error="invalid credentials"), 401
    if not user.is_active:
        return jsonify(error="account deactivated"), 403
    code = getattr(user, id_field)
    token = create_access_token(identity=str(user.id), additional_claims={"role": role, "code": code})
    name = getattr(user, "full_name", None) or getattr(user, "name", None) or user.username
    return jsonify(access_token=token, role=role, redirect=redirect,
                   user={"id": code, "name": name})


def _limit():
    return current_app.config["LOGIN_RATE_LIMIT"]


@bp.post("/student/login")
@limiter.limit(_limit)
def student_login():
    return _login(Student, "student_code", "student_id", "student", "/student/welcome")


@bp.post("/teacher/login")
@limiter.limit(_limit)
def teacher_login():
    return _login(Teacher, "teacher_code", "teacher_id", "teacher", "/teacher/dashboard")


@bp.post("/admin/login")
@limiter.limit(_limit)
def admin_login():
    return _login(AdminUser, "username", "username", "admin", "/admin/dashboard")


@bp.post("/logout")
@jwt_required()
def logout():
    db.session.add(TokenBlocklist(jti=get_jwt()["jti"]))
    db.session.commit()
    return jsonify(message="logged out")
