CREATE TABLE operation (
  id              text        PRIMARY KEY,
  kind            text        NOT NULL CHECK (kind IN ('payment')),
  user_id         text        NOT NULL REFERENCES app_user (id),
  registration_id text        NOT NULL REFERENCES registration (id),
  status          text        NOT NULL CHECK (status IN ('pending', 'running', 'succeeded', 'failed')),
  version         bigint      NOT NULL DEFAULT 1 CHECK (version >= 1),
  attempts        integer     NOT NULL DEFAULT 0,
  result          jsonb,
  error           jsonb,
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX operation_one_active_payment
  ON operation (registration_id) WHERE status IN ('pending', 'running');

CREATE TABLE outbox (
  seq            bigserial   PRIMARY KEY,
  id             uuid        NOT NULL UNIQUE,
  topic          text        NOT NULL,
  type           text        NOT NULL,
  entity_type    text        NOT NULL,
  entity_id      text        NOT NULL,
  entity_version bigint      NOT NULL,
  data           jsonb       NOT NULL,
  occurred_at    timestamptz NOT NULL DEFAULT now(),
  published_at   timestamptz
);

CREATE INDEX outbox_unpublished ON outbox (seq) WHERE published_at IS NULL;

CREATE TABLE processed_message (
  handler      text        NOT NULL,
  event_id     uuid        NOT NULL,
  processed_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (handler, event_id)
);

CREATE TABLE notification (
  id         bigserial   PRIMARY KEY,
  user_id    text        NOT NULL REFERENCES app_user (id),
  type       text        NOT NULL,
  data       jsonb       NOT NULL,
  event_id   uuid        NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, event_id, type)
);

CREATE TABLE ws_ticket (
  ticket_hash  text        PRIMARY KEY CHECK (char_length(ticket_hash) = 64),
  user_id      text        NOT NULL REFERENCES app_user (id),
  session_hash text        NOT NULL,
  expires_at   timestamptz NOT NULL,
  used_at      timestamptz,
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ws_ticket_expires ON ws_ticket (expires_at);
