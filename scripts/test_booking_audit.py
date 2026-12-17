import unittest

from booking_audit import inspect_page


class BookingAuditTest(unittest.TestCase):
    def test_description_in_source(self):
        for meta, status in [
            ('<META content="Запись" NAME="Description">', 'ok'),
            ('<meta name="description" content="  ">', 'missing'),
            ('<!-- <meta name="description" content="Пример"> -->', 'missing'),
            ('', 'missing'),
        ]:
            with self.subTest(meta=meta):
                page = f'<html><head>{meta}</head><body><div id="root"></div></body></html>'
                self.assertEqual(inspect_page(page), status)

    def test_unexpected_or_incomplete_page(self):
        for page in ['<head></head>Service unavailable', '<head>', '<div id="root"></div>']:
            self.assertEqual(inspect_page(page), 'no_data')
