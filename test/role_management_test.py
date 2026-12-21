"""Authorization checks for configurable role hierarchy and user management."""
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from starlette.requests import Request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "platform" / "api"))
from app import NewUser, create_user, require_lower_role, require_user_action  # noqa: E402


class Connection:
    ranks = {"oberbuergermeister": 40, "bereichsleitung": 30,
             "abteilungsleitung": 20, "mitarbeiter": 10}

    def __init__(self, capabilities=(), target_role="mitarbeiter", target_scope="demo"):
        self.capabilities = set(capabilities)
        self.target_role = target_role
        self.target_scope = target_scope

    def execute(self, query, params):
        if "FROM role_hierarchy" in query:
            return Result({"rank": self.ranks[params[0]]})
        if "FROM role_capabilities" in query:
            return Result({"enabled": True} if params in self.capabilities else None)
        if "FROM users" in query:
            return Result({"id": params[0], "role": self.target_role, "scope": self.target_scope})
        return Result(None)


class Result:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


class RoleManagementTest(unittest.TestCase):
    def test_new_user_uses_generated_internal_id(self):
        class UserConnection:
            def __init__(self):
                self.statements = []

            def execute(self, query, params):
                self.statements.append((query, params))
                return Result(None)

        connection = UserConnection()

        @contextmanager
        def fake_db():
            yield connection

        data = NewUser(role="mitarbeiter", password="a long password", email="person@example.invalid", display_name="Beispiel Person")
        actor = {"id": "admin", "role": "admin", "scope": "demo"}
        request = Request({"type": "http", "method": "POST", "path": "/api/admin/users", "headers": []})
        with patch("app.db", fake_db), patch("app.require_csrf"), patch("app.require_capability"), patch("app.require_delegable_role"), patch("app.password_hash", return_value="hash"):
            result = create_user(data, request, actor)
        self.assertRegex(result["id"], r"^user-[0-9a-f]{24}$")
        self.assertEqual(connection.statements[1][1][0], result["id"])
        self.assertEqual(connection.statements[2][1], ("admin", result["id"]))

    def test_lower_role_only(self):
        connection = Connection()
        actor = {"id": "lead", "role": "bereichsleitung", "scope": "demo"}
        require_lower_role(connection, actor, "mitarbeiter")
        with self.assertRaises(HTTPException):
            require_lower_role(connection, actor, "oberbuergermeister")

    def test_user_action_requires_capability_and_lower_target(self):
        actor = {"id": "lead", "role": "bereichsleitung", "scope": "demo"}
        with self.assertRaises(HTTPException):
            require_user_action(Connection(), actor, "user_create", "target")
        allowed = Connection(capabilities={("bereichsleitung", "user_create")})
        self.assertEqual(require_user_action(allowed, actor, "user_create", "target")["id"], "target")
        allowed.target_role = "oberbuergermeister"
        with self.assertRaises(HTTPException):
            require_user_action(allowed, actor, "user_create", "target")

    def test_cross_scope_rejected_and_admin_unrestricted(self):
        admin = {"id": "admin", "role": "admin", "scope": "demo"}
        with self.assertRaises(HTTPException):
            require_user_action(Connection(target_scope="other"), admin, "user_delete", "target")
        target = require_user_action(Connection(target_role="oberbuergermeister"), admin, "user_delete", "target")
        self.assertEqual(target["role"], "oberbuergermeister")


if __name__ == "__main__":
    unittest.main()
