"""
Single source of truth for the raw-value -> weight conversion.

Every place a SensorReading's weight is needed - device detail, readings history, the
dashboard, and (via cylinder_specs.gas_percentage_remaining) the Android app's gas
percentage - goes through calculate_weight()/reading_to_dict() so the formula lives in
exactly one place instead of being re-typed at each call site.

Weight is always in kilograms (kg) - devices.tare_kg and cylinder_specs.GAS_CAPACITY_KG are
kg, so calibrating a device with a reference_weight in any other unit (e.g. grams) will
silently produce a weight on the wrong scale, and gas_percentage_remaining's result will
be nonsense (most often clamped to 0 or 100) even though nothing errors.
"""
from typing import Optional

from src import models


def calculate_weight(raw_value: Optional[float], offset: float, gain: float) -> Optional[float]:
    """weight (kg) = (raw_value + offset) * gain. None if there's no raw reading yet."""
    if raw_value is None:
        return None
    return (raw_value + offset) * gain


def calibration_from_two_point(
    zero_reading: float, reference_reading: float, reference_weight: float
) -> tuple[float, float]:
    """
    Derive (offset, gain) from a two-point calibration instead of asking for them
    directly: a reading with nothing on the device (zero_reading) and a reading with a
    known weight on it (reference_reading at reference_weight).

    reference_weight must be in kg - see the module docstring for why.

    Solving weight = (raw_value + offset) * gain for weight=0 at zero_reading and
    weight=reference_weight at reference_reading gives:
        offset = -zero_reading
        gain = reference_weight / (reference_reading - zero_reading)

    Callers must ensure reference_reading != zero_reading (ZeroDivisionError otherwise) -
    schemas.DeviceCalibration validates this before it reaches here.
    """
    offset = -zero_reading
    gain = reference_weight / (reference_reading - zero_reading)
    return offset, gain


def reading_to_dict(reading: models.SensorReading, offset: float, gain: float) -> dict:
    """The calibrated-reading shape used by schemas.SensorReadingResponse everywhere it's built."""
    return {
        "time": reading.time,
        "device_id": reading.device_id,
        "raw_value": reading.raw_value,
        "weight": calculate_weight(reading.raw_value, offset, gain),
        "battery_voltage": reading.battery_voltage,
        "temperature": reading.temperature,
    }
