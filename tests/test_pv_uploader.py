import unittest
from pathlib import Path

from pv_uploader import (
    InverterReading,
    InvalidInverterResponse,
    correct_energy_decimal,
    parse_inverter_response,
)


FIXTURE_PATH = Path(__file__).parents[1] / "spec" / "home.cgi"


class InverterParserTests(unittest.TestCase):
    def test_parses_sanitized_fixture_with_zever_local_decimal_correction(self):
        response = FIXTURE_PATH.read_text(encoding="utf-8")

        self.assertEqual(
            parse_inverter_response(response),
            InverterReading(power_w=45, energy_today_wh=8090),
        )

    def test_applies_single_decimal_correction(self):
        self.assertEqual(correct_energy_decimal("8.9"), "8.09")
        self.assertEqual(correct_energy_decimal("0.4"), "0.04")
        self.assertEqual(correct_energy_decimal("8.90"), "8.90")

    def test_rejects_non_ok_status(self):
        response = FIXTURE_PATH.read_text(encoding="utf-8").replace("\nOK\n", "\nError\n")

        with self.assertRaises(InvalidInverterResponse):
            parse_inverter_response(response)


if __name__ == "__main__":
    unittest.main()
