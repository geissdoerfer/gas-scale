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

The only state this needs beyond the reading history itself is each device's last
displayed percentage (models.Device.displayed_fill_percentage), so the hysteresis gate
has something to compare against - it is state, not a cache, so it's never recomputed
from scratch.
"""
from datetime import timedelta
from statistics import median
from typing import Optional

from sqlalchemy.orm import Session

from src import models
from src.calibration import calculate_weight
from src.cylinder_specs import gas_percentage_remaining

MEDIAN_WINDOW = timedelta(minutes=5)
INCREASE_THRESHOLD = 15  # percentage points; an increase must exceed this to be trusted
QUANTUM = 5  # percentage points; the displayed value is always a multiple of this


def _round_to_quantum(pct: float) -> int:
    return QUANTUM * round(pct / QUANTUM)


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

    None if there's no cylinder_type set yet, or no usable weight data at all (neither
    case changes any previously displayed value - there's simply nothing new to show).
    """
    if not device.cylinder_type:
        return None

    latest = db.query(models.SensorReading).filter(
        models.SensorReading.device_id == device.device_id
    ).order_by(models.SensorReading.time.desc()).first()

    if latest is None:
        return None

    filtered_weight = _median_filtered_weight_kg(db, device, latest.time)
    if filtered_weight is None:
        return device.displayed_fill_percentage

    raw_pct = gas_percentage_remaining(filtered_weight, device.cylinder_type)
    if raw_pct is None:
        return device.displayed_fill_percentage

    quantized = _round_to_quantum(raw_pct)

    if device.displayed_fill_percentage is None or quantized <= device.displayed_fill_percentage:
        device.displayed_fill_percentage = quantized
    elif quantized - device.displayed_fill_percentage > INCREASE_THRESHOLD:
        device.displayed_fill_percentage = quantized
    # else: increase too small to trust yet - keep showing the current value

    db.commit()
    return device.displayed_fill_percentage
