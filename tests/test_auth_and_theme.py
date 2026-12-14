"""
Automated Tests for ForestGuard AI Authentication (Register / Login / PBKDF2 Hashing)
and Global SQLite Theme Persistence across Modules.
"""

from modules.auth import (
    hash_password,
    verify_password,
    register_user,
    authenticate_user,
    ensure_default_demo_user,
    DEMO_USER_EMAIL,
    DEMO_USER_PASSWORD
)
from modules.database import (
    init_db,
    get_app_setting,
    set_app_setting,
    get_user_by_email,
    update_user_theme
)


def test_password_hashing_and_verification():
    """Salted PBKDF2 hashing should verify valid passwords and reject wrong/malformed hashes."""
    hashed = hash_password("ForestWatch#99")
    assert "$" in hashed
    assert hashed != "ForestWatch#99"
    assert verify_password("ForestWatch#99", hashed) is True
    assert verify_password("WrongPassword", hashed) is False
    assert verify_password("ForestWatch#99", "invalid-no-salt") is False


def test_register_and_login_flow(tmp_path):
    """Users can register, duplicate emails are rejected, and valid logins succeed cleanly."""
    db_file = str(tmp_path / "test_auth.db")
    init_db(db_file)

    # Validation errors
    ok_bad_email, _, _ = register_user("Priya Rao", "not-an-email", "Secret123", db_path=db_file)
    assert ok_bad_email is False

    ok_short_pw, _, _ = register_user("Priya Rao", "priya@forest.in", "123", db_path=db_file)
    assert ok_short_pw is False

    # Valid registration
    ok_reg, msg_reg, user = register_user(
        "Priya Rao",
        "Priya@Forest.IN",
        "Canopy@2026",
        role="Field Ranger",
        preferred_theme="Dark",
        db_path=db_file
    )
    assert ok_reg is True, msg_reg
    assert user is not None
    assert user["email"] == "priya@forest.in"
    assert user["role"] == "Field Ranger"
    assert "password_hash" not in user

    # Duplicate email rejection
    ok_dup, _, _ = register_user("Priya Duplicate", "priya@forest.in", "Another@123", db_path=db_file)
    assert ok_dup is False

    # Authenticate valid & invalid passwords
    ok_login, _, logged_user = authenticate_user("PRIYA@forest.in", "Canopy@2026", db_path=db_file)
    assert ok_login is True
    assert logged_user["user_id"] == user["user_id"]

    ok_bad_login, _, no_user = authenticate_user("priya@forest.in", "WrongPass", db_path=db_file)
    assert ok_bad_login is False
    assert no_user is None


def test_default_demo_user_and_global_theme_persistence(tmp_path):
    """Demo user seeds idempotently and global theme persists via app_settings + user profile."""
    db_file = str(tmp_path / "test_theme.db")
    init_db(db_file)

    ensure_default_demo_user(db_path=db_file)
    ensure_default_demo_user(db_path=db_file)  # idempotent check

    ok_demo, _, demo_user = authenticate_user(DEMO_USER_EMAIL, DEMO_USER_PASSWORD, db_path=db_file)
    assert ok_demo is True
    assert demo_user["email"] == DEMO_USER_EMAIL

    # Default global theme
    assert get_app_setting("ui_theme", "Light", db_path=db_file) == "Light"

    # Update global theme and user preference
    assert set_app_setting("ui_theme", "Dark", db_path=db_file) is True
    assert get_app_setting("ui_theme", "Light", db_path=db_file) == "Dark"

    assert update_user_theme(DEMO_USER_EMAIL, "Dark", db_path=db_file) is True
    stored_user = get_user_by_email(DEMO_USER_EMAIL, db_path=db_file)
    assert stored_user["preferred_theme"] == "Dark"
