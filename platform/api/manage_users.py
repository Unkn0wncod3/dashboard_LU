"""Local one-time account bootstrap; passwords are read from stdin, never stored in files."""
from __future__ import annotations

import getpass
import sys
from pathlib import Path

from app import db, password_hash


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[1] != "set-password":
        raise SystemExit("Usage: python manage_users.py set-password USER_ID")
    user_id = sys.argv[2]
    password = getpass.getpass("Neues Passwort: ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\r\n")
    if len(password) < 12 or len(password) > 200:
        raise SystemExit("Passwort muss 12 bis 200 Zeichen lang sein")
    with db() as connection:
        row = connection.execute("SELECT id FROM users WHERE id=%s AND active", (user_id,)).fetchone()
        if not row:
            raise SystemExit("Konto nicht gefunden")
        statement = (Path(__file__).parent / "migrations" / "bootstrap_password.sql").read_text(encoding="utf-8")
        connection.execute(statement, (password_hash(password), user_id))
        connection.execute("DELETE FROM sessions WHERE user_id=%s", (user_id,))
        connection.execute("INSERT INTO audit_events(actor_id,action,resource_id) VALUES ('local-bootstrap','user.password_reset',%s)", (user_id,))
    print(f"Passwort in PostgreSQL aktualisiert: {user_id}")


if __name__ == "__main__":
    main()
