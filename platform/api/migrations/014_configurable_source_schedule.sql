-- The timer interval is configured through the environment on API startup.
ALTER TABLE source_refresh_schedule
  DROP CONSTRAINT IF EXISTS source_refresh_schedule_interval_minutes_check;
ALTER TABLE source_refresh_schedule
  ADD CONSTRAINT source_refresh_schedule_interval_minutes_check
  CHECK (interval_minutes BETWEEN 15 AND 1440);
