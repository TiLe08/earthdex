import unittest

from scripts import location_guard as guard

LEAKS = [
    "at (-10.12, -67.45)", "near the bend, 10.12, -67.45 in the forest", "10.12 south, 67.45 west",
    "10.1 degrees south and 67.4 degrees west", "Latitude of the site is about 10.12", "lat\u2248-10.12",
    "10d07m24s S 67d27m00s W", "567890 mE 8881234 mN", "567890, 8881234", "geohash 6qk3zv1b", "geo:-10.12,-67.45", "tile 19LEJ",
    "https://zoom.earth/#view=-10.12,-67.45,12z", "https://yandex.com/maps/?ll=-67.4%2C-10.1",
    "https://example.org/map?center=-10.1,-67.4", "https://caltopo.com/map.html#ll=-10.1,-67.4",
    "-10,1234; -67,4567", "10.1234\u00b0 south", "(\u221210.1234, \u221267.4567)", "minus 10.1234, minus 67.4567",
    "12 km north-east of Rio Branco", "300 m SW of the village of Demo", "-10.1234, -67.4567", "10.12\u00b0S 67.45\u00b0W",
    "![lidar](x.png)", "https://example.org/lidar.webp", "<img src=x>",
]
FINE = [
    "points: [[30, 12.33, 10.33], [36, -1.12, 0.25]]", "points: [[12.33, 10.33], [36.10, 11.25]]", "95% interval (0.12, 0.45)",
    "between 12.34 and 45.67 m", "sites at 12.10, 14.25, 19.50 and 22.75 m", "0.7 m above, 65 to 70 m", "2024-09-27",
    "NDVI fell from 0.55, 0.27", "south of the river, west bank", "Zenodo record 10214943", "10.5066/P14CHGKS", "3,150 km\u00b2",
    "r = 0.98, p = 0.01", "about 10 km north of the coast", "folio 12, 34 recto", "https://doi.org/10.1038/s41586-023-06589-9",
]


class GuardTests(unittest.TestCase):
    def test_catches_locations(self):
        for text in LEAKS:
            self.assertTrue(guard.scan_text(text, prose=True, place=True), text)

    def test_leaves_ordinary_numbers_alone(self):
        for text in FINE:
            self.assertEqual(guard.scan_text(text, prose=True, place=True), [], text)

    def test_history_can_say_where_something_happened(self):
        text = "The battle was 12 km north of Paris."
        self.assertTrue(guard.scan_text(text, place=True))
        self.assertEqual(guard.scan_text(text, prose=True), [])


if __name__ == "__main__":
    unittest.main()
