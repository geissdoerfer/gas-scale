"""
Cylinder sizes and percentage calculations for the Android app's account-less pairing
flow (see android/app_plan.md) and the dashboard.

Only the gas capacity is fixed per size. The empty (tare) weight differs between
cylinders of the same size, so the user enters it (devices.tare_kg).
"""

from typing import List, Optional, Tuple

# Nominal gas fill in kg when full. Keyed by schemas.CylinderType value.
GAS_CAPACITY_KG: dict[str, float] = {
    "3kg": 3.0,
    "5kg": 5.0,
    "6kg": 6.0,
    "7.5kg": 7.5,
    "12.5kg": 12.5,
    "50kg": 50.0,
    "60kg": 60.0,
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
    weight_kg: float, cylinder_type: Optional[str], tare_kg: Optional[float]
) -> Optional[int]:
    """Percentage of gas remaining, clamped to [0, 100]. None if type or tare is unknown."""
    capacity_kg = GAS_CAPACITY_KG.get(cylinder_type) if cylinder_type else None
    if capacity_kg is None or tare_kg is None:
        return None

    pct = (weight_kg - tare_kg) / capacity_kg * 100.0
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
