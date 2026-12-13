CREATE TABLE panel_window (
  hero         text        NOT NULL,
  window_start timestamptz NOT NULL,
  window_end   timestamptz NOT NULL,
  wins         bigint      NOT NULL CHECK (wins >= 0),
  batch_id     bigint      NOT NULL,
  written_at   timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (hero, window_start),
  CHECK (window_end > window_start)
);

CREATE TABLE panel_state (
  id            integer     PRIMARY KEY CHECK (id = 1),
  last_batch_id bigint,
  updated_at    timestamptz NOT NULL DEFAULT now()
);

INSERT INTO panel_state (id) VALUES (1);
