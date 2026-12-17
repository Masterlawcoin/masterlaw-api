import base64
import json
import time
import unittest
from unittest.mock import patch
import server

C = {"SUPABASE_URL": "https://example.supabase.co",
     "MAIL_MCP_RESOURCE_URL": "https://mail.example.com/mcp",
     "MAIL_MCP_MAILBOX": "pilot@masterlaw.cl",
     "MAIL_MCP_USER_ID": "user-a", "MAIL_MCP_OAUTH_CLIENT_ID": "client-a"}
USER = {"id": "user-a", "email": "pilot@masterlaw.cl", "email_confirmed_at": "yes"}


def token(**changes):
    claims = {"iss": C["SUPABASE_URL"] + "/auth/v1",
              "aud": C["MAIL_MCP_RESOURCE_URL"], "client_id": "client-a",
              "sub": "user-a", "exp": int(time.time()) + 60}
    claims.update(changes)
    return "test." + base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=") + ".test"


class Tests(unittest.TestCase):
    def test_bound_claims(self):
        self.assertEqual(server.claims_for(C, token(), USER)["sub"], "user-a")
        for change in ({"client_id": "other"}, {"aud": "authenticated"},
                       {"sub": "other"}, {"iss": "https://other"}, {"exp": 0}):
            with self.assertRaises(PermissionError):
                server.claims_for(C, token(**change), USER)
        with self.assertRaises(PermissionError):
            server.claims_for(C, token(), {**USER, "email": "other@masterlaw.cl"})

    @patch("server.rows")
    def test_inactive_broker(self, rows):
        rows.return_value = [{"activo": True, "puede_correos": False, "codigo": "K"}]
        with self.assertRaises(PermissionError):
            server.active_broker(C)

    @patch("server.rows")
    def test_mailbox_filter(self, rows):
        server.recent(C, 10)
        self.assertEqual(rows.call_args.kwargs["mailbox"], "eq.pilot@masterlaw.cl")
        with self.assertRaises(ValueError):
            server.recent(C, 1000)

    @patch("server.rows")
    def test_crm_broker_filter_and_duplicate(self, rows):
        rows.return_value = [{"id": 1}, {"id": 2}]
        self.assertIsNone(server.find_crm(C, "K", "person@example.com"))
        self.assertEqual(rows.call_args.kwargs["broker_code"], "eq.K")

    @patch("server.find_crm", return_value=123)
    def test_candidate_not_verified(self, find):
        raw = b"From: Person <person@example.com>\r\nSubject: hello\r\n\r\n"
        event = server.parse_headers(raw, 1, C, "K", "2026-12-17T00:00:00+00:00")
        self.assertIsNone(event["crm_id"])
        self.assertEqual(event["metadata"]["candidate_crm_id"], 123)

    def test_server_construction(self):
        self.assertIsNotNone(server.build(C).streamable_http_app())

    @patch("server.active_broker")
    @patch("server.api", side_effect=PermissionError)
    def test_unverified_token_rejected(self, api, broker):
        import asyncio
        self.assertIsNone(asyncio.run(server.Verifier(C).verify_token(token())))
        broker.assert_not_called()


if __name__ == "__main__":
    unittest.main()
