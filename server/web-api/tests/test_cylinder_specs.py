"""
Tests for src/cylinder_specs.py's battery_percentage - the piecewise-linear
single-cell Li-ion discharge curve.
"""
from src.cylinder_specs import battery_percentage


class TestBatteryPercentage:
    def test_breakpoints_exact(self):
        """The curve's own breakpoints must map to their exact percentages."""
        assert battery_percentage(4.20) == 100
        assert battery_percentage(3.90) == 80
        assert battery_percentage(3.60) == 20
        assert battery_percentage(3.00) == 0

    def test_above_full_clamps_to_100(self):
        assert battery_percentage(4.5) == 100

    def test_below_cutoff_clamps_to_0(self):
        assert battery_percentage(2.5) == 0

    def test_midpoint_of_initial_steep_drop(self):
        # Halfway between (4.20, 100) and (3.90, 80).
        assert battery_percentage(4.05) == 90

    def test_midpoint_of_flat_plateau(self):
        # Halfway between (3.90, 80) and (3.60, 20) - the long flat middle section,
        # where a straight 3.2-4.2V line would have read noticeably higher than 50%.
        assert battery_percentage(3.75) == 50

    def test_midpoint_of_final_steep_drop(self):
        # Halfway between (3.60, 20) and (3.00, 0).
        assert battery_percentage(3.30) == 10

    def test_plateau_is_steeper_in_percentage_per_volt_than_a_straight_line(self):
        """The whole point of the three segments: a real cell's voltage barely moves
        across most of its capacity, which - inverted into this voltage -> percentage
        mapping - means percentage must swing *more* per volt in the plateau than a
        single straight 3.2-4.2V line would give, not less. (The two outer segments
        are correspondingly shallower in percentage-per-volt terms: that's the steep
        voltage drop at each end of a real discharge curve, seen from the other side.)
        """
        pct_top = battery_percentage(3.90)
        pct_bottom = battery_percentage(3.60)
        plateau_pct_per_volt = (pct_top - pct_bottom) / (3.90 - 3.60)

        straight_line_pct_per_volt = 100.0 / (4.20 - 3.20)

        assert plateau_pct_per_volt > straight_line_pct_per_volt
