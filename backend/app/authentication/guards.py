"""Role-based access control. Enforced on the backend, not just in React routes."""
from functools import wraps

from flask import jsonify
from flask_jwt_extended import get_jwt, verify_jwt_in_request

from ..extensions import db, jwt
from ..models import AuditLog, TokenBlocklist


@jwt.token_in_blocklist_loader
def is_revoked(_header, payload):
    return TokenBlocklist.query.filter_by(jti=payload["jti"]).first() is not None


def roles_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            verify_jwt_in_request()
            if get_jwt().get("role") not in roles:
                return jsonify(error="forbidden"), 403
            return fn(*a, **kw)
        return wrapper
    return deco


def audit(action: str, target: str = None, details: dict = None):
    """Record a sensitive admin action. Caller commits."""
    claims = get_jwt()
    db.session.add(AuditLog(actor_role=claims["role"], actor_ref=claims["code"],
                            action=action, target=target, details=details))
