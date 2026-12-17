# MASTERLAW MAIL MCP V1 — isolated Chile pilot

Draft implementation, not deployed. The existing Express/Vercel API is unchanged.
This module uses Python 3.12, MCP Streamable HTTP and Titan Email IMAP/SMTP over TLS.
Its first deployment is deliberately limited to one configured mailbox/auth subject.
No public or bulk sending endpoint, no production outbox insertion, no CRM updates,
no attachment/body import and no modification to broker portfolios.

## Existing Supabase objects
- `ml_broker_usuarios`: live active/can-mail permission + broker code.
- `ml_crm_clientes`: read-only unique exact sender+current broker match. A candidate
  ID is metadata, not a trusted CRM association (From addresses can be spoofed).
- `ml_inbound_mail_events`: mailbox+UID idempotent insert of inbound headers.
- `ml_mailbox_sync_state`: cursor, UIDVALIDITY and successful sync timestamp.
- Existing `ml_v23_communication_outbox` is left untouched because its legacy
  dispatch worker may automatically send queued entries.
- Existing Workseat tables are not authorization sources; clients can write own
  integration records. Expose no arbitrary account, recipient, SQL or table inputs.

## Activation gates
1. In Titan Webmail enable access by other apps for the pilot account. If Titan
   supports an application-specific password, use one; keep MFA enabled. Do not
   put any password or Supabase service role key in Git, chat or client config.
2. Use a dedicated private secret manager for the following environment variables:
   
   SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, SUPABASE_SERVICE_ROLE_KEY,
   MAIL_MCP_MAILBOX, MAIL_MCP_USER_ID (confirmed Supabase Auth UUID),
   MAIL_MCP_OAUTH_CLIENT_ID (dedicated OAuth client UUID),
   MAIL_MCP_RESOURCE_URL (unique HTTPS URL ending /mcp),
   MAIL_MCP_TITAN_APP_PASSWORD, MAIL_MCP_TEST_MARKER (private durable path).

3. Configure the Supabase OAuth authorization server + dedicated client for the
   actual MCP client's redirect URI, authorization consent and PKCE. Have an
   administrator review the existing Auth configuration before enabling it. The
   JWT must contain the dedicated resource URL in aud (not just authenticated)
   and the dedicated client_id. If necessary implement a narrowly scoped custom
   access-token hook after reviewing any existing hook; never change ordinary
   users' tokens. Confirm that GET /auth/v1/user validates these tokens. This
   module does not create or configure the OAuth client or hook.
4. Deploy as a separate always-on process behind an HTTPS reverse proxy; default
   loopback port 8000. Preserve the public Host header and expose /mcp and the SDK
   protected-resource metadata endpoint. Configure body/connection limits,
   rate limiting, redacted logs and blocked access to internal worker operations.
   Do not deploy as the existing Express/Vercel server. Only a dedicated trusted
   operator can run worker commands, with secrets isolated per mailbox.
5. Install and test:

       python -m pip install -r requirements.txt
       python -m unittest -v
       python server.py serve

   Before inviting users, live-test correct OAuth login, wrong user/client,
   missing resource audience, expired/revoked tokens and disabled broker. All
   unauthorized access must fail. No legacy JWT fallback.
6. After confirming Titan credentials, ensure the existing mailbox sync worker
   does not target the pilot. Inspect existing rows and conflicting cursors.
   Run a single controlled self-test, only from the operator:

       python server.py self-test

   It sends one fixed message to the same mailbox, then verifies receipt by
   Message-ID in IMAP. The private marker prevents repeated SMTP submission.
   A failure or timeout must be reconciled manually; never clear the marker
   automatically. The test must explicitly return both booleans true.
7. Run the inbound sync only after checking schema and existing cursor ownership:

       python server.py sync

   It reads up to 25 latest headers on first sync; next runs process 25 new UIDs
   in order. It never marks messages read. No historical backfill. On UIDVALIDITY
   change or unknown cursor ownership it stops for manual review. Only schedule
   via a single non-overlapping worker (e.g. flock, every 5 minutes) after the
   live test. Alert on failure without recording provider response secrets.
8. Connect MCP for the pilot broker using OAuth; available tools are mail_status
   and mail_recent. Review candidate matches and verify that no other broker's
   records can be retrieved. Client sending, drafts, attachments, full bodies,
   automatic replies, outbox reconciliation, delivery/bounce monitoring and
   multi-broker enrollment are separate gates, not enabled in this pilot.

## Rollback

Stop only this dedicated server/worker, revoke its OAuth client and its Titan app
password, remove its secret configuration. Retain pilot audit records according
to policy. No existing API, broker assignment or mail dispatch worker changes
are required. Never delete existing CRM or mail records as part of rollback.

## Reference
- https://support.titan.email/hc/en-us/articles/25005307786905
- https://support.titan.email/hc/en-us/articles/900000215446
- https://supabase.com/docs/guides/auth/oauth-server
- https://github.com/modelcontextprotocol/python-sdk
