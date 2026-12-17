from itertools import chain
import json
import os
import re
import subprocess
import sys
from pathlib import Path


BOT = 'github-actions[bot]'
COMMENT_MARKER = '<!-- booking-audit:booking:observation -->'


def lookup(pages, marker):
    candidates = []
    for issue in chain.from_iterable(pages):
        if 'pull_request' in issue or issue['number'] == 22:
            continue
        body = issue['body'] or ''
        if (issue['user'] or {}).get('login') == BOT and marker in body:
            return {'previous': issue['html_url'], 'candidates': []}

        # Send only relevant excerpts to the agent, never the entire issue history.
        text = issue['title'] + '\n' + body
        booking = re.search(r'\bbooking\b|страниц\w*\s+(?:онлайн[- ]?)?записи|запис[ьи] на звонок', text, re.I)
        description = re.search(r'\bdescription\b|описани', text, re.I)
        if booking and description:
            start = description.start()
            candidates.append({'url': issue['html_url'], 'title': issue['title'],
                               'excerpt': text[max(0, start - 180):start + 240]})
    return {'previous': '', 'candidates': candidates}


def publish_observation(pages, result):
    endpoint = f"repos/{os.environ['GH_REPO']}/issues"
    for comment in chain.from_iterable(pages):
        if ((comment['user'] or {}).get('login') == BOT
                and (comment['body'] or '').split('\n', 1)[0] == COMMENT_MARKER):
            method, path = 'PATCH', f"comments/{comment['id']}"
            break
    else:
        method, path = 'POST', '22/comments'
    subprocess.run(['gh', 'api', '--silent', '-X', method, f'{endpoint}/{path}',
                    '-f', f'body={COMMENT_MARKER}\n{result}'], check=True)


if __name__ == '__main__':
    pages = json.load(sys.stdin)
    if sys.argv[1] == 'lookup':
        print(json.dumps(lookup(pages, os.environ['MARKER']), ensure_ascii=False))
    elif sys.argv[1] == 'comment':
        publish_observation(pages, Path(sys.argv[2]).read_text())
    else:
        sys.exit('Expected lookup or comment')
