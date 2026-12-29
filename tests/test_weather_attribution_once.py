"""The WeatherAPI attribution and range are stated once, not twice in a row."""
import json
import unittest

from chatify import weatherapi_contract as w

META = {"place": "Bengaluru, Karnataka, India", "timezone": "Asia/Kolkata", "retrieved": "2026-12-29 00:45 UTC",
        "valid": "2026-12-29T06:15", "forecast": False}
EV = [{"n": 1, "source": "weatherapi-weather", "title": "WeatherAPI current conditions",
       "text": "WEATHERAPI_FACTS_JSON:" + json.dumps({"meta": META, "fields": [
           {"field": "temp_c", "label": "Temperature", "unit": "C", "value": 21.8}]})}]
KEY = "1:2026-12-29T06:15:temp_c"


class AttributionOnce(unittest.TestCase):
    def test_the_paragraph_keeps_the_attribution_when_nothing_else_carries_it(self):
        out = w.render(json.dumps({"answer": [{"fact_id": KEY}]}), EV)
        self.assertIn("Weather data by WeatherAPI.com", out)
        self.assertIn("Only current conditions and a 3-day daily forecast are available here", out)

    def test_the_paragraph_drops_it_when_the_app_already_says_it(self):
        out = w.render(json.dumps({"answer": [{"fact_id": KEY}]}), EV, attribution=False)
        self.assertNotIn("Weather data by WeatherAPI.com", out)
        self.assertNotIn("3-day daily forecast are available here", out)
        self.assertIn("predictions, not guarantees", out)
        self.assertIn("Missing fields are unknown, not zero", out)

    def test_the_values_are_unaffected(self):
        on = w.render(json.dumps({"answer": [{"fact_id": KEY}]}), EV)
        off = w.render(json.dumps({"answer": [{"fact_id": KEY}]}), EV, attribution=False)
        self.assertIn("21.8 C", on)
        self.assertIn("21.8 C", off)


if __name__ == "__main__":
    unittest.main()
