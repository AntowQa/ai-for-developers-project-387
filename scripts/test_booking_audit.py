import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audit_issues import COMMENT_MARKER, lookup, publish_observation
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

    def test_unexpected_html_is_available_for_diagnosis(self):
        with tempfile.TemporaryDirectory() as tmp, patch('booking_audit.urlopen') as request:
            response = request.return_value.__enter__.return_value
            response.status, response.url = 200, 'https://example.org/booking'
            response.headers.get_content_type.return_value = 'text/html'
            response.read.return_value = b'<head></head>Maintenance'
            collect(response.url, Path(tmp))
            report = json.loads((Path(tmp) / 'report.json').read_text())
            self.assertEqual(report['status'], 'no_data')
            self.assertIn('error', report)
            self.assertEqual((Path(tmp) / 'page.html').read_bytes(), response.read.return_value)

    def test_lookup_checks_bodies_across_pages_and_prefers_bot_marker(self):
        issue = dict(number=501, title='SEO', body='На странице записи нет meta description',
                     html_url='https://github.com/o/r/issues/501', user={'login': 'owner'})
        pages = [[dict(issue, number=22), dict(issue, pull_request={}),
                  dict(issue, body='На главной нет meta description')] * 167, [issue]]
        result = lookup(pages, '<!-- marker -->')
        self.assertEqual(result['previous'], '')
        self.assertEqual([item['url'] for item in result['candidates']], [issue['html_url']])
        pages.append([dict(issue, body='<!-- marker -->', user={'login': 'github-actions[bot]'},
                           html_url='https://github.com/o/r/issues/24', number=24)])
        self.assertEqual(lookup(pages, '<!-- marker -->'),
                         {'previous': 'https://github.com/o/r/issues/24', 'candidates': []})

    @patch.dict(os.environ, GH_REPO='o/r')
    def test_only_update_the_audit_bots_own_marked_comment(self):
        bot = {'login': 'github-actions[bot]'}
        other = [{'user': bot, 'body': 'Триаж', 'id': 5},
                 {'user': {'login': 'owner'}, 'body': COMMENT_MARKER, 'id': 6}]
        with patch('audit_issues.subprocess.run') as run:
            publish_observation([other], 'no_data')
            self.assertIn('repos/o/r/issues/22/comments', run.call_args.args[0])
            self.assertIn('POST', run.call_args.args[0])
            marked = {'user': bot, 'body': COMMENT_MARKER + '\nПредыдущий отчёт', 'id': 7}
            publish_observation([[marked], other], 'ok')
            self.assertIn('repos/o/r/issues/comments/7', run.call_args.args[0])
            self.assertIn('PATCH', run.call_args.args[0])
            self.assertIn('body=' + COMMENT_MARKER + '\nok', run.call_args.args[0])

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
