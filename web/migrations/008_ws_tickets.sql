CREATE TABLE ws_ticket (
  ticket_hash  text        PRIMARY KEY CHECK (char_length(ticket_hash) = 64),
  user_id      text        NOT NULL REFERENCES app_user (id),
  session_hash text        NOT NULL,
  expires_at   timestamptz NOT NULL,
  used_at      timestamptz,
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ws_ticket_expires ON ws_ticket (expires_at);
