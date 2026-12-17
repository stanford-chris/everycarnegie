import unittest
from unittest import mock

import carnegie_places as pl
import carnegie_post_preview as cp

ROW = {"name": "Roswell", "city": "Roswell", "region": "New Mexico",
       "country": "United States", "address": "123 W. 3rd St.",
       "lat": "33.395359", "lon": "-104.523144"}


def at(address, city):
    return {"address": address, "city": city}


class TestMatch(unittest.TestCase):
    def test_same_number_street_and_town(self):
        self.assertTrue(pl.matches(ROW, "123 W 3rd St, Roswell, NM 88201, USA"))
        self.assertTrue(pl.matches(at("510 Second Ave.", "Vinton"),
                                   "510 2nd Ave, Vinton, IA 52349, USA"))

    def test_different_number_is_rejected(self):
        self.assertFalse(pl.matches(at("305 S. Main St", "Jefferson"),
                                    "321 S Main St, Jefferson, WI 53549, USA"))
        self.assertFalse(pl.matches(at("328 Arapahoe Street", "Thermopolis"),
                                    "344 Arapahoe St, Thermopolis, WY 82443, USA"))

    def test_other_town_or_street_is_rejected(self):
        self.assertFalse(pl.matches(ROW, "123 W 3rd St, Carlsbad, NM, USA"))
        self.assertFalse(pl.matches(ROW, "123 W 2nd St, Roswell, NM, USA"))

    def test_no_street_number_cannot_match(self):
        self.assertFalse(pl.matches(at("Main Street", "Dingle"), "Main Street, Dingle"))


class TestMapUrl(unittest.TestCase):
    def test_matched_entry_wins_over_pin(self):
        store = {cp.library_id(ROW): {"place_id": "ChIJx"}}
        with mock.patch.object(cp, "places", return_value=store):
            self.assertIn("query_place_id=ChIJx", cp.map_url(ROW))

    def test_pin_when_unmatched_and_nothing_without_coordinates(self):
        with mock.patch.object(cp, "places", return_value={}):
            self.assertEqual(cp.map_url(ROW),
                             "https://www.google.com/maps?q=33.395359,-104.523144")
            self.assertEqual(cp.map_url({**ROW, "lat": "", "lon": ""}), "")


if __name__ == "__main__":
    unittest.main()
