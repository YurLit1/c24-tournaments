INSERT INTO tournament (id, game, starts_at, slots, available, fee_minor, registration_open) VALUES
  ('t-final', 'Dota 2: фінал', '2027-06-19 12:00+03', 2, 0, 0, false);

INSERT INTO registration (id, user_id, tournament_id, nickname, status, expires_at) VALUES
  ('r-final-a', 'u-player2', 't-final', 'trinity',  'confirmed', now() + interval '15 minutes'),
  ('r-final-b', 'u-player3', 't-final', 'morpheus', 'confirmed', now() + interval '15 minutes');

INSERT INTO match (id, tournament_id, round, a_reg_id, b_reg_id) VALUES
  ('m-final', 't-final', 1, 'r-final-a', 'r-final-b');
