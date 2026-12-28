-- User-entered cylinder tare weight, and the new cylinder sizes
-- (3 / 5 / 6 / 7.5 / 12.5 / 50 / 60 kg; 12 and 45 kg are gone).
--
-- Run right before deploying the matching web-api: it can't start serving devices without
-- the column, and returns errors for any device still set to a removed size. Safe to run
-- again, e.g. if someone picked 12 or 45 kg in between.
BEGIN;

ALTER TABLE devices ADD COLUMN IF NOT EXISTS tare_kg FLOAT;

-- Removed sizes: back to "not configured", the user has to choose again.
UPDATE devices SET cylinder_type = NULL
WHERE cylinder_type NOT IN ('3kg', '5kg', '6kg', '7.5kg', '12.5kg', '50kg', '60kg');

-- Levels computed from the old placeholder tare weights. Also covers the sizes that stay:
-- those devices show no level until a tare is entered.
UPDATE devices SET displayed_fill_percentage = NULL
WHERE tare_kg IS NULL OR cylinder_type IS NULL;

COMMENT ON COLUMN devices.cylinder_type IS 'Gas capacity: one of 3kg / 5kg / 6kg / 7.5kg / 12.5kg / 50kg / 60kg. Null until set in the app or dashboard.';
COMMENT ON COLUMN devices.tare_kg IS 'Empty weight of the attached cylinder in kg, entered by the user. Null until set; no fill level without it.';

COMMIT;
