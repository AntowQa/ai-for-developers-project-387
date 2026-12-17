import json
import sys
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from urllib.request import urlopen


class BookingPage(HTMLParser):
    in_head = complete_head = root = description = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == 'head':
            self.in_head = True
        if tag == 'div' and attributes.get('id') == 'root':
            self.root = True
        if tag == 'meta' and self.in_head:
            name = (attributes.get('name') or '').lower()
            if name == 'description' and (attributes.get('content') or '').strip():
                self.description = True

    def handle_endtag(self, tag):
        if tag == 'head' and self.in_head:
            self.complete_head = True
            self.in_head = False


def inspect_page(html):
    page = BookingPage()
    page.feed(html)
    page.close()
    if not (page.complete_head and page.root):
        return 'no_data'
    return 'ok' if page.description else 'missing'


def collect(url, directory):
    report = {'url': url, 'check': 'meta-description', 'status': 'no_data'}
    try:
        with urlopen(url, timeout=100) as response:
            report['http'] = response.status
            if (response.status == 200 and response.url == url
                    and response.headers.get_content_type() == 'text/html'):
                html = response.read()
                (directory / 'page.html').write_bytes(html)
                report['status'] = inspect_page(html.decode('utf-8'))
                if report['status'] == 'no_data':
                    report['error'] = 'Expected a complete head and div#root'
            else:
                report['error'] = 'Unexpected status, redirect or content type'
    except (OSError, HTTPException, UnicodeError) as error:
        report['error'] = str(error)
    (directory / 'report.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    collect(sys.argv[1], Path(sys.argv[2]))
