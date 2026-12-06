"""
Cylinder capacity reference table and percentage calculations for the Android app's
account-less pairing flow (see android/app_plan.md).

The tare/full weights below are PLACEHOLDER estimates for common LPG cylinder sizes and
have NOT been verified against real hardware or a specific manufacturer's cylinders.
Confirm real values before trusting percentage_remaining in production.
"""

from typing import List, NamedTuple, Optional, Tuple


class CylinderSpec(NamedTuple):
    tare_kg: float  # empty cylinder weight
    full_kg: float  # gross weight (tare + nominal gas fill) when full


# Keyed by schemas.CylinderType value.
CYLINDER_SPECS: dict[str, CylinderSpec] = {
    "3kg": CylinderSpec(tare_kg=5.5, full_kg=8.5),
    "6kg": CylinderSpec(tare_kg=8.0, full_kg=14.0),
    "12kg": CylinderSpec(tare_kg=14.0, full_kg=26.0),
    "45kg": CylinderSpec(tare_kg=25.0, full_kg=70.0),
}

# Single-cell Li-ion discharge curve, approximated as three linear segments (voltage,
# percentage) instead of one straight line from empty to full - a real cell holds
# voltage much flatter across the middle of its capacity than a straight line would
# suggest, and drops steeply at both ends. Descending by voltage; the first two points
# bound the initial steep drop, the middle two bound the long flat plateau, the last
# two bound the final steep drop near empty. Standard reference points for a single
# cell, not fitted to this device's own cells - revisit if real cells behave
# differently in practice.
BATTERY_DISCHARGE_CURVE: List[Tuple[float, float]] = [
    (4.20, 100.0),  # full charge
    (3.90, 80.0),   # end of the initial steep drop
    (3.60, 20.0),   # start of the final steep drop
    (3.00, 0.0),    # cutoff / empty
]

# Below this, a device's status is reported as "low_battery" (devices.py, readings.py).
LOW_BATTERY_VOLTAGE = 3.4


def gas_percentage_remaining(
    weight_kg: float, cylinder_type: Optional[str]
) -> Optional[int]:
    """Percentage of usable gas remaining, clamped to [0, 100]. None if type is unknown."""
    spec = CYLINDER_SPECS.get(cylinder_type) if cylinder_type else None
    if spec is None:
        return None

    span = spec.full_kg - spec.tare_kg
    if span <= 0:
        return None

    pct = (weight_kg - spec.tare_kg) / span * 100.0
    return round(max(0.0, min(100.0, pct)))


def battery_percentage(voltage: float) -> int:
    """Battery charge percentage estimated from voltage via the piecewise-linear
    discharge curve in BATTERY_DISCHARGE_CURVE, clamped to [0, 100]."""
    curve = BATTERY_DISCHARGE_CURVE

    if voltage >= curve[0][0]:
        return round(curve[0][1])
    if voltage <= curve[-1][0]:
        return round(curve[-1][1])

    for (v_hi, pct_hi), (v_lo, pct_lo) in zip(curve, curve[1:]):
        if v_lo <= voltage <= v_hi:
            frac = (voltage - v_lo) / (v_hi - v_lo)
            return round(pct_lo + frac * (pct_hi - pct_lo))

    # Unreachable: the two bounds checks above cover anything outside curve's range,
    # and the loop covers every segment within it.
    raise AssertionError(f"voltage {voltage} not covered by BATTERY_DISCHARGE_CURVE")
