DROP INDEX registration_one_active;

ALTER TABLE registration
  DROP CONSTRAINT registration_nickname_check,
  ADD CONSTRAINT registration_nickname_check CHECK (char_length(nickname) BETWEEN 3 AND 48);

INSERT INTO tournament (id, game, starts_at, slots, available, fee_minor) VALUES
  ('t-open', 'Rocket League: відкритий кубок', '2027-08-07 12:00+03', 100000, 100000, 0);
