"""Request validation helpers. Every route validates input on the server."""
import re
from ..models.org import BOARDS


class ValidationError(Exception):
    def __init__(self, errors: dict):
        super().__init__("validation failed")
        self.errors = errors


def require(data: dict, fields: list[str]) -> dict:
    """Return cleaned (stripped) values or raise ValidationError listing missing fields."""
    if not isinstance(data, dict):
        raise ValidationError({"_": "JSON body required"})
    missing = {f: "required" for f in fields if data.get(f) in (None, "")}
    if missing:
        raise ValidationError(missing)
    return {f: data[f].strip() if isinstance(data[f], str) else data[f] for f in fields}


def check_password(pw: str) -> None:
    if not isinstance(pw, str) or len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
        raise ValidationError({"password": "at least 8 characters with letters and digits"})


def check_board(board: str) -> None:
    if board not in BOARDS:
        raise ValidationError({"education_board": f"must be one of {', '.join(BOARDS)}"})


def check_email(email: str) -> None:
    if not isinstance(email, str) or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValidationError({"email": "invalid email"})
