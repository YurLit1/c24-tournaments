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
