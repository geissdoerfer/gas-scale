"""
Stable, hysteresis-gated fill-level percentage shown to users, built on top of
cylinder_specs.gas_percentage_remaining.

A cylinder's true weight only ever decreases between swaps (consumption), except for a
sudden increase when a fuller cylinder is swapped in. Everything else that looks like an
increase - load cell drift, temperature, vibration, a single bad ADC sample - is noise.
This module turns the raw, jittery weight signal into a percentage that:
  - is smoothed against single-sample outliers (median over a trailing time window,
    not a fixed sample count - irregular reporting/gaps just mean fewer samples in the
    window, down to one),
  - only moves in 5-point steps, so it doesn't flicker with small noise,
  - drops immediately on a real decrease, but only jumps up on a decisive increase
    (more than 15 points) - smaller apparent increases are assumed to be noise.

The only state the *live* value needs beyond the reading history itself is each
device's last displayed percentage (models.Device.displayed_fill_percentage), so the
hysteresis gate has something to compare against - it is state, not a cache, so it's
never recomputed from scratch.

History (compute_fill_level_history) deliberately stores nothing extra: raw_value is
already kept for every reading, so the whole pipeline - median filter, cylinder-%,
quantize, hysteresis - can always be replayed over a time range on demand. That means
fixing a device's calibration or cylinder_type later (as happened before this was
written - see the git history) automatically corrects the entire history next time it's
viewed, instead of leaving old, now-wrong values baked into a table somewhere.
"""
from datetime import datetime, timedelta
from statistics import median
from typing import List, Optional

from sqlalchemy.orm import Session

from src import models
from src.calibration import calculate_weight
from src.cylinder_specs import gas_percentage_remaining

MEDIAN_WINDOW = timedelta(minutes=5)
INCREASE_THRESHOLD = 15  # percentage points; an increase must exceed this to be trusted
QUANTUM = 5  # percentage points; the displayed value is always a multiple of this


def _round_to_quantum(pct: float) -> int:
    return QUANTUM * round(pct / QUANTUM)


def _naive(dt: datetime) -> datetime:
    """
    Strip tzinfo if present, for comparing datetimes from sources that disagree on
    timezone-awareness without raising TypeError.

    Confirmed directly against the real database: sensor_readings.time comes back
    timezone-aware from Postgres (psycopg3 returns TIMESTAMPTZ as aware UTC) but naive
    from the SQLite used in tests - and start/end passed into
    compute_fill_level_history can themselves be either (aware if the caller passed an
    explicit "...Z" query param, e.g. the frontend's Date.toISOString(); naive if the
    endpoint fell back to datetime.utcnow()). Everything here is UTC regardless, so
    comparing with tzinfo stripped from both sides is always correct, not just
    crash-avoiding.
    """
    return dt.replace(tzinfo=None) if dt.tzinfo is not None else dt


def _apply_hysteresis(previous: Optional[int], quantized: int) -> int:
    """
    Decide whether `quantized` (this evaluation's candidate value) replaces `previous`
    (the last displayed value, None if there isn't one yet).
    """
    if previous is None or quantized <= previous:
        return quantized
    if quantized - previous > INCREASE_THRESHOLD:
        return quantized
    return previous  # increase too small to trust yet


def set_cylinder(device: models.Device, cylinder_type: str, tare_kg: float) -> None:
    """
    Change a device's cylinder type and tare weight. Does not commit.

    The displayed percentage was relative to the old values, so on an actual change it's
    dropped - otherwise the hysteresis gate would treat a correct value up to
    INCREASE_THRESHOLD points higher as noise and keep showing the old one.
    """
    if (device.cylinder_type, device.tare_kg) != (cylinder_type, tare_kg):
        device.displayed_fill_percentage = None
    device.cylinder_type = cylinder_type
    device.tare_kg = tare_kg


def set_calibration(device: models.Device, offset: float, gain: float) -> None:
    """Change a device's calibration. Does not commit. Drops the displayed percentage on
    an actual change, for the same reason as set_cylinder."""
    if (device.offset, device.gain) != (offset, gain):
        device.displayed_fill_percentage = None
    device.offset = offset
    device.gain = gain


def _median_filtered_weight_kg(db: Session, device: models.Device, at_time) -> Optional[float]:
    """
    Median calibrated weight (kg) over the trailing MEDIAN_WINDOW ending at at_time,
    using whatever readings in that window actually carry a raw_value - could be one,
    or none (e.g. only battery/temperature pings arrived recently).
    """
    readings = db.query(models.SensorReading).filter(
        models.SensorReading.device_id == device.device_id,
        models.SensorReading.time > at_time - MEDIAN_WINDOW,
        models.SensorReading.time <= at_time,
    ).all()

    weights = [
        calculate_weight(r.raw_value, device.offset, device.gain)
        for r in readings
        if r.raw_value is not None
    ]
    if not weights:
        return None

    return median(weights)


def update_displayed_percentage(db: Session, device: models.Device) -> Optional[int]:
    """
    Recompute a device's stable, hysteresis-gated fill percentage from its recent
    readings, persist it (commits), and return it.

    None if the cylinder type or tare isn't set yet, or no usable weight data at all (neither
    case changes any previously displayed value - there's simply nothing new to show).
    """
    if not device.cylinder_type or device.tare_kg is None:
        return None

    latest = db.query(models.SensorReading).filter(
        models.SensorReading.device_id == device.device_id
    ).order_by(models.SensorReading.time.desc()).first()

    if latest is None:
        return None

    filtered_weight = _median_filtered_weight_kg(db, device, latest.time)
    if filtered_weight is None:
        return device.displayed_fill_percentage

    raw_pct = gas_percentage_remaining(filtered_weight, device.cylinder_type, device.tare_kg)
    if raw_pct is None:
        return device.displayed_fill_percentage

    quantized = _round_to_quantum(raw_pct)
    device.displayed_fill_percentage = _apply_hysteresis(device.displayed_fill_percentage, quantized)

    db.commit()
    return device.displayed_fill_percentage


def compute_fill_level_history(
    db: Session, device: models.Device, start, end
) -> List[dict]:
    """
    Replay the same pipeline update_displayed_percentage uses, but over every reading in
    (start, end] instead of just the latest one, returning only the points where the
    displayed value actually changed - a sparse step function, since most readings won't
    move a 5%-quantized, hysteresis-gated value at all.

    Readings from up to MEDIAN_WINDOW before `start` are fetched too (not returned) so
    the median filter and the hysteresis gate both have real context right at the start
    of the range, instead of starting cold.

    Returns [] if the cylinder type or tare isn't set, or no readings at all in range.
    """
    if not device.cylinder_type or device.tare_kg is None:
        return []

    readings = db.query(models.SensorReading).filter(
        models.SensorReading.device_id == device.device_id,
        models.SensorReading.time > start - MEDIAN_WINDOW,
        models.SensorReading.time <= end,
    ).order_by(models.SensorReading.time.asc()).all()

    if not readings:
        return []

    points = []
    displayed: Optional[int] = None
    last_emitted: Optional[int] = None
    window: List[models.SensorReading] = []

    for reading in readings:
        window.append(reading)
        cutoff = reading.time - MEDIAN_WINDOW
        while window[0].time <= cutoff:
            window.pop(0)

        weights = [
            calculate_weight(r.raw_value, device.offset, device.gain)
            for r in window
            if r.raw_value is not None
        ]
        if not weights:
            continue  # no usable weight yet - displayed value (if any) is unchanged

        raw_pct = gas_percentage_remaining(median(weights), device.cylinder_type, device.tare_kg)
        if raw_pct is None:
            continue

        quantized = _round_to_quantum(raw_pct)
        displayed = _apply_hysteresis(displayed, quantized)

        if _naive(reading.time) < _naive(start):
            continue  # warm-up only - not part of the requested range

        if displayed != last_emitted:
            points.append({"time": reading.time, "percentage_remaining": displayed})
            last_emitted = displayed

    # A step function with a single point can't be drawn as a line - if nothing ever
    # changed (a real possibility: consumption over a short window can easily be too
    # small to cross even one 5-point quantum), add a closing point at the last actual
    # reading in range so the chart can still show the flat value held across the range,
    # instead of one invisible dot.
    last_reading_time = readings[-1].time
    if (
        displayed is not None
        and _naive(last_reading_time) >= _naive(start)
        and (not points or points[-1]["time"] != last_reading_time)
    ):
        points.append({"time": last_reading_time, "percentage_remaining": displayed})

    return points
