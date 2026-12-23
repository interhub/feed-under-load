from itsdangerous import BadSignature, URLSafeTimedSerializer

SESSION_MAX_AGE_SECONDS = 30 * 24 * 60 * 60
SESSION_SALT = "feed.session"


def sign_session(secret: str, user_id: int) -> str:
    return URLSafeTimedSerializer(secret, salt=SESSION_SALT).dumps(user_id)


def read_session(secret: str, token: str) -> int | None:
    """Return the user id, or None for a forged, damaged or expired token."""
    serializer = URLSafeTimedSerializer(secret, salt=SESSION_SALT)
    try:
        user_id = serializer.loads(token, max_age=SESSION_MAX_AGE_SECONDS)
    except BadSignature:
        return None
    return user_id if isinstance(user_id, int) else None
