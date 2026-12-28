"""
Tests for the stable, hysteresis-gated fill-level percentage (src/fill_level.py).
"""
from datetime import datetime, timedelta

import pytest

from src import models
from src.fill_level import (
    compute_fill_level_history,
    set_calibration,
    set_cylinder,
    update_displayed_percentage,
)


def make_device(db_session, device_id, cylinder_type="12.5kg", tare_kg=14.0, offset=0.0, gain=1.0):
    """Defaults: percentage = (weight_kg - 14) / 12.5, before rounding to the nearest 5."""
    device = models.Device(
        device_id=device_id,
        pairing_secret=f"secret-{device_id}",
        cylinder_type=cylinder_type,
        tare_kg=tare_kg,
        offset=offset,
        gain=gain,
    )
    db_session.add(device)
    db_session.commit()
    db_session.refresh(device)
    return device


def add_reading(db_session, device_id, time, raw_value, battery_voltage=12.6):
    reading = models.SensorReading(
        time=time, device_id=device_id, raw_value=raw_value, battery_voltage=battery_voltage
    )
    db_session.add(reading)
    db_session.commit()
    return reading


@pytest.mark.devices
class TestUpdateDisplayedPercentage:
    def test_no_cylinder_type_returns_none(self, db_session):
        device = make_device(db_session, "fl_no_cylinder", cylinder_type=None)
        add_reading(db_session, device.device_id, datetime.utcnow(), raw_value=20.0)

        result = update_displayed_percentage(db_session, device)

        assert result is None
        assert device.displayed_fill_percentage is None

    def test_no_readings_returns_none(self, db_session):
        device = make_device(db_session, "fl_no_readings")

        result = update_displayed_percentage(db_session, device)

        assert result is None

    def test_first_reading_accepted_unconditionally(self, db_session):
        device = make_device(db_session, "fl_first")
        add_reading(db_session, device.device_id, datetime.utcnow(), raw_value=20.0)  # 50%

        result = update_displayed_percentage(db_session, device)

        assert result == 50
        assert device.displayed_fill_percentage == 50

    def test_cylinder_type_change_shows_small_increase(self, db_session):
        device = make_device(db_session, "fl_type_change")
        add_reading(db_session, device.device_id, datetime.utcnow(), raw_value=14.0)
        assert update_displayed_percentage(db_session, device) == 0  # empty

        set_calibration(device, offset=-5.0, gain=1.0)  # 9kg
        set_cylinder(device, "6kg", 8.0)  # (9-8)/6 = 17% -> 15, within INCREASE_THRESHOLD

        assert update_displayed_percentage(db_session, device) == 15

    def test_tare_change_shows_small_increase(self, db_session):
        device = make_device(db_session, "fl_tare_change")
        add_reading(db_session, device.device_id, datetime.utcnow(), raw_value=20.25)
        assert update_displayed_percentage(db_session, device) == 50

        set_cylinder(device, "12.5kg", 13.0)  # 58% -> 60, within INCREASE_THRESHOLD

        assert update_displayed_percentage(db_session, device) == 60

    def test_no_tare_returns_none(self, db_session):
        """Devices configured before the tare was user-entered."""
        device = make_device(db_session, "fl_no_tare", tare_kg=None)
        now = datetime.utcnow()
        add_reading(db_session, device.device_id, now, raw_value=20.0)

        assert update_displayed_percentage(db_session, device) is None
        assert compute_fill_level_history(db_session, device, now - timedelta(hours=1), now) == []

    def test_calibration_change_shows_small_increase(self, db_session):
        device = make_device(db_session, "fl_cal_change")
        add_reading(db_session, device.device_id, datetime.utcnow(), raw_value=20.0)
        assert update_displayed_percentage(db_session, device) == 50

        set_calibration(device, offset=1.2, gain=1.0)

        assert update_displayed_percentage(db_session, device) == 60

    def test_reapplying_same_settings_keeps_hysteresis(self, db_session):
        device = make_device(db_session, "fl_reapply")
        t0 = datetime.utcnow()
        add_reading(db_session, device.device_id, t0, raw_value=20.0)
        assert update_displayed_percentage(db_session, device) == 50

        set_cylinder(device, "12.5kg", 14.0)
        set_calibration(device, offset=0.0, gain=1.0)
        add_reading(db_session, device.device_id, t0 + timedelta(minutes=10), raw_value=21.2)  # 60%

        assert update_displayed_percentage(db_session, device) == 50

    def test_quantizes_to_nearest_5(self, db_session):
        device = make_device(db_session, "fl_quantize")
        # weight=19.2 -> (19.2-14)/12.5*100 = 41.6 -> gas_percentage_remaining rounds to 42 -> nearest 5 is 40
        add_reading(db_session, device.device_id, datetime.utcnow(), raw_value=19.2)

        result = update_displayed_percentage(db_session, device)

        assert result == 40

    def test_decrease_accepted_immediately(self, db_session):
        device = make_device(db_session, "fl_decrease")
        t0 = datetime.utcnow()
        add_reading(db_session, device.device_id, t0, raw_value=20.0)  # 50%
        assert update_displayed_percentage(db_session, device) == 50

        # 10 minutes later (outside the 5-minute median window of the first reading) and
        # much lower - a real decrease should be accepted right away.
        add_reading(db_session, device.device_id, t0 + timedelta(minutes=10), raw_value=17.6)  # 30%
        result = update_displayed_percentage(db_session, device)

        assert result == 30

    def test_small_increase_rejected(self, db_session):
        device = make_device(db_session, "fl_small_increase")
        t0 = datetime.utcnow()
        add_reading(db_session, device.device_id, t0, raw_value=17.6)  # 30%
        assert update_displayed_percentage(db_session, device) == 30

        # +10 points - noise/drift territory, must not move the display.
        add_reading(db_session, device.device_id, t0 + timedelta(minutes=10), raw_value=18.8)  # 40%
        result = update_displayed_percentage(db_session, device)

        assert result == 30

    def test_large_increase_accepted(self, db_session):
        device = make_device(db_session, "fl_large_increase")
        t0 = datetime.utcnow()
        add_reading(db_session, device.device_id, t0, raw_value=17.6)  # 30%
        assert update_displayed_percentage(db_session, device) == 30

        # +20 points (> 15) - a real cylinder swap, must be accepted.
        add_reading(db_session, device.device_id, t0 + timedelta(minutes=10), raw_value=20.0)  # 50%
        result = update_displayed_percentage(db_session, device)

        assert result == 50

    def test_increase_of_exactly_threshold_rejected(self, db_session):
        """">15" must be a strict inequality - exactly 15 is still not trusted."""
        device = make_device(db_session, "fl_exact_threshold")
        t0 = datetime.utcnow()
        add_reading(db_session, device.device_id, t0, raw_value=17.6)  # 30%
        assert update_displayed_percentage(db_session, device) == 30

        # +15 points exactly.
        add_reading(db_session, device.device_id, t0 + timedelta(minutes=10), raw_value=19.4)  # 45%
        result = update_displayed_percentage(db_session, device)

        assert result == 30

    def test_outlier_smoothed_out_by_median(self, db_session):
        """A single wild reading among several normal ones in the same window must not
        swing the result toward it."""
        device = make_device(db_session, "fl_outlier")
        t0 = datetime.utcnow()
        for minute in range(4):
            add_reading(db_session, device.device_id, t0 + timedelta(minutes=minute), raw_value=20.0)  # 50%
        # The 5th reading, still within the same 5-minute window, is a wild outlier.
        add_reading(db_session, device.device_id, t0 + timedelta(minutes=4), raw_value=0.0)  # 0%

        result = update_displayed_percentage(db_session, device)

        # median([20,20,20,20,0]) = 20 -> still 50%, the outlier is outvoted.
        assert result == 50

    def test_median_window_excludes_readings_older_than_5_minutes(self, db_session):
        """Gaps in reporting just mean fewer samples in the window, not stale ones
        bleeding in from outside it."""
        device = make_device(db_session, "fl_window_gap")
        t0 = datetime.utcnow()
        add_reading(db_session, device.device_id, t0, raw_value=0.0)  # 0% - old, outside the window
        add_reading(db_session, device.device_id, t0 + timedelta(minutes=10), raw_value=20.0)  # 50% - the only in-window sample

        result = update_displayed_percentage(db_session, device)

        # If the old 0% reading leaked in, this would be pulled down. It must not be.
        assert result == 50

    def test_latest_reading_without_raw_value_still_uses_window(self, db_session):
        """A trailing battery-only ping (no raw_value) anchors the window's end time,
        but the actual weight still comes from an earlier in-window reading."""
        device = make_device(db_session, "fl_battery_only")
        t0 = datetime.utcnow()
        add_reading(db_session, device.device_id, t0, raw_value=20.0)  # 50%
        add_reading(db_session, device.device_id, t0 + timedelta(minutes=1), raw_value=None)

        result = update_displayed_percentage(db_session, device)

        assert result == 50


@pytest.mark.devices
class TestComputeFillLevelHistory:
    """Test compute_fill_level_history - the same pipeline as update_displayed_percentage,
    replayed over a range instead of just the latest reading."""

    def test_no_cylinder_type_returns_empty(self, db_session):
        device = make_device(db_session, "fh_no_cylinder", cylinder_type=None)
        t0 = datetime.utcnow()
        add_reading(db_session, device.device_id, t0, raw_value=20.0)

        result = compute_fill_level_history(db_session, device, t0, t0 + timedelta(hours=1))

        assert result == []

    def test_no_readings_returns_empty(self, db_session):
        device = make_device(db_session, "fh_no_readings")

        result = compute_fill_level_history(
            db_session, device, datetime.utcnow(), datetime.utcnow() + timedelta(hours=1)
        )

        assert result == []

    def test_sparse_step_function(self, db_session):
        """Only points where the displayed value actually changes are returned - a
        rejected small increase produces no point at all."""
        device = make_device(db_session, "fh_sparse")
        t0 = datetime.utcnow()
        add_reading(db_session, device.device_id, t0, raw_value=20.0)  # 50%
        add_reading(db_session, device.device_id, t0 + timedelta(minutes=10), raw_value=17.6)  # 30% - decrease, accepted
        add_reading(db_session, device.device_id, t0 + timedelta(minutes=20), raw_value=18.8)  # 40% - +10, rejected
        add_reading(db_session, device.device_id, t0 + timedelta(minutes=30), raw_value=20.0)  # 50% - +20, accepted

        result = compute_fill_level_history(db_session, device, t0, t0 + timedelta(minutes=40))

        assert [(p["time"], p["percentage_remaining"]) for p in result] == [
            (t0, 50),
            (t0 + timedelta(minutes=10), 30),
            (t0 + timedelta(minutes=30), 50),
        ]

    def test_flat_value_gets_a_closing_point_to_draw_a_line(self, db_session):
        """If the value never changes across several readings (e.g. consumption too
        small to cross even one 5-point quantum over a short window - this is what a
        real device's data looked like), a single point can't be drawn as a line. A
        closing point at the last reading lets the chart show the flat value held
        across the whole range instead of one invisible dot."""
        device = make_device(db_session, "fh_flat")
        t0 = datetime.utcnow()
        for minute in range(5):
            # Tiny raw_value jitter - median-filtered, all land on the same 50% quantum.
            add_reading(db_session, device.device_id, t0 + timedelta(minutes=minute), raw_value=20.0 + minute * 0.001)

        result = compute_fill_level_history(db_session, device, t0, t0 + timedelta(minutes=10))

        assert [(p["time"], p["percentage_remaining"]) for p in result] == [
            (t0, 50),
            (t0 + timedelta(minutes=4), 50),
        ]

    def test_warms_up_hysteresis_from_before_start_without_emitting_it(self, db_session):
        """A reading just before `start` still feeds the hysteresis gate (so a real
        decrease right at the window's edge is recognized as a decrease), but isn't
        itself included in the returned points."""
        device = make_device(db_session, "fh_warmup")
        t0 = datetime.utcnow()
        warmup_time = t0 + timedelta(minutes=2)  # within the 5-minute lookback of start
        start = t0 + timedelta(minutes=6)
        visible_time = t0 + timedelta(minutes=16)

        add_reading(db_session, device.device_id, warmup_time, raw_value=20.0)  # 50%, before start
        add_reading(db_session, device.device_id, visible_time, raw_value=17.6)  # 30%, after start

        result = compute_fill_level_history(db_session, device, start, visible_time + timedelta(minutes=1))

        assert result == [{"time": visible_time, "percentage_remaining": 30}]

    def test_readings_after_end_are_excluded(self, db_session):
        device = make_device(db_session, "fh_end_bound")
        t0 = datetime.utcnow()
        add_reading(db_session, device.device_id, t0, raw_value=20.0)  # 50%, in range
        add_reading(db_session, device.device_id, t0 + timedelta(minutes=10), raw_value=17.6)  # 30%, after end

        result = compute_fill_level_history(db_session, device, t0, t0 + timedelta(minutes=5))

        assert result == [{"time": t0, "percentage_remaining": 50}]
