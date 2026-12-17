import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from booking_audit import collect, inspect_page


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

    def test_timeout_does_not_confirm_a_fix(self):
        with tempfile.TemporaryDirectory() as tmp, patch('booking_audit.urlopen', side_effect=TimeoutError):
            collect('https://example.org/booking', Path(tmp))
            report = json.loads((Path(tmp) / 'report.json').read_text())
            self.assertEqual(report['status'], 'no_data')

    def test_publication_is_limited_to_one_new_finding(self):
        script = Path(__file__).with_name('create-finding.sh').resolve()
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            gh = directory / 'gh'
            gh.write_text('#!/bin/sh\necho "$@" >> calls\n')
            gh.chmod(0o700)
            (directory / 'finding.md').write_text('Описание отсутствует.')
            env = dict(os.environ, PATH=tmp + os.pathsep + os.environ['PATH'], APP_URL='https://example.org',
                       MARKER='<!-- test -->', RUN_URL='https://example.org/run', GITHUB_RUN_ATTEMPT='1')
            for status, previous, allowed in [('no_data', '', False), ('ok', '', False),
                                              ('missing', 'issue', False), ('missing', '', True),
                                              ('missing', '', False)]:
                result = subprocess.run(['bash', script], cwd=tmp, capture_output=True,
                                        env=dict(env, STATUS=status, PREVIOUS=previous))
                self.assertEqual(result.returncode == 0, allowed, result.stderr)
            calls = (directory / 'calls').read_text().splitlines()
            self.assertEqual(len(calls), 1)
            self.assertIn('issue create --label needs-triage', calls[0])
            body = (directory / 'publication/body.md').read_text()
            for expected in [env['MARKER'], env['RUN_URL'], 'booking-audit-1', 'Описание отсутствует.',
                             'Добавить непустой', 'Повторить аудит', '`ok`']:
                self.assertIn(expected, body)
