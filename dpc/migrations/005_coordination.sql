CREATE TABLE role_generation (
  role          text        NOT NULL,
  generation    bigint      NOT NULL CHECK (generation > 0),
  owner         text        NOT NULL,
  registered_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY (role, generation)
);

CREATE TABLE match_assignment (
  player_id   text        PRIMARY KEY REFERENCES player_rating (player_id),
  match_id    text        NOT NULL CHECK (char_length(match_id) BETWEEN 1 AND 64),
  role        text        NOT NULL,
  generation  bigint      NOT NULL,
  owner       text        NOT NULL,
  assigned_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE operation_history (
  id         bigserial   PRIMARY KEY,
  role       text        NOT NULL,
  owner      text        NOT NULL,
  generation bigint      NOT NULL,
  player_id  text        NOT NULL,
  match_id   text        NOT NULL,
  accepted   boolean     NOT NULL,
  reason     text,
  at         timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX operation_history_role ON operation_history (role, id);
