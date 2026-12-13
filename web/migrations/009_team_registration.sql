ALTER TABLE registration
  ADD COLUMN team_members jsonb,
  ADD CONSTRAINT registration_team_members_check CHECK (
    team_members IS NULL
    OR (jsonb_typeof(team_members) = 'array' AND jsonb_array_length(team_members) BETWEEN 2 AND 5)
  );
