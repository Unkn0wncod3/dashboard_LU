-- Permit the independently operated Mängelmelder worker to run every ten minutes.
ALTER TABLE source_refresh_schedule
  DROP CONSTRAINT IF EXISTS source_refresh_schedule_interval_minutes_check;
ALTER TABLE source_refresh_schedule
  ADD CONSTRAINT source_refresh_schedule_interval_minutes_check
  CHECK (interval_minutes BETWEEN 10 AND 1440);
