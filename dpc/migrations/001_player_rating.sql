CREATE TABLE player_rating (
  player_id text    PRIMARY KEY CHECK (char_length(player_id) BETWEEN 1 AND 64),
  rating    integer NOT NULL,
  version   bigint  NOT NULL DEFAULT 0 CHECK (version >= 0)
);
