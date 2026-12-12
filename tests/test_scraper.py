import json
import unittest

from silencio.scraper import parse_page


class ScraperTests(unittest.TestCase):
    def test_parse_next_payload_and_map_fields(self):
        payload = '"resultStore":' + json.dumps({"results": [{"id": 42, "fuel": "Gasolina", "price": {"viewPrice": True, "price": 12000}, "vehicle": {"modelYear": 2020}, "brand": {"name": "Ford"}}]}) + ',"total":1,"pageCount":1'
        html = '<script>self.__next_f.push([1,' + json.dumps(payload) + '])</script>'
        rows, pages, total = parse_page(html)
        self.assertEqual((pages, total), (1, 1))
        self.assertEqual(rows[0]["id"], 42)
        self.assertEqual(rows[0]["price"], 12000)
        self.assertEqual(rows[0]["year"], 2020)

    def test_changed_source_fails_explicitly(self):
        with self.assertRaises(ValueError):
            parse_page("<html>no data</html>")
