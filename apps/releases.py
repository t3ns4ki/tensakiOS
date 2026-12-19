#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Read public GitHub release metadata. Never run an asset, edit pacman or request a token."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, urlopen

PROJECT = 't3ns4ki/tensakiOS'
TRUST = Path('/usr/share/tensakios/trust')
STATE = Path(os.environ.get('XDG_CONFIG_HOME', Path.home() / '.config')) / 'tensakios'
VERSION = re.compile(r'(\d{1,6})\.(\d{1,6})(?:\.(\d{1,6}))?(?:-(alpha|beta|rc)(?:[.-]?(\d{1,6}))?)?')
ISO = re.compile(r'tensakiOS-(.+)-x86_64\.iso')


def version_key(value):
    match = VERSION.fullmatch(value)
    if not match:
        raise ValueError('Invalid tensakiOS image version')
    major, minor, patch, stage, revision = match.groups()
    return (int(major), int(minor), int(patch or 0),
            ('alpha', 'beta', 'rc', None).index(stage), int(revision or 1))


def repository(value):
    if not isinstance(value, str) or not re.fullmatch(
            r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?/[a-zA-Z0-9_.-]{1,100}', value):
        raise ValueError('Expected a GitHub repository in OWNER/REPO format')
    if value.split('/')[1] in ('.', '..') or value.lower().endswith('.git'):
        raise ValueError('Invalid GitHub repository name')
    return value


def api(repo, path=''):
    url = 'https://api.github.com/repos/' + repository(repo) + path
    request = Request(url, headers={'Accept': 'application/vnd.github+json',
                                    'User-Agent': 'tensakiOS-Update'})
    with urlopen(request, timeout=10) as response:
        if response.geturl() != url:
            raise ValueError('GitHub repository moved. Check its new owner before reconnecting.')
        data = response.read(4 * 1024 * 1024 + 1)
    if len(data) > 4 * 1024 * 1024:
        raise ValueError('GitHub response too large')
    return json.loads(data)


def public_repo(repo):
    info = api(repo)
    if (not isinstance(info, dict) or info.get('private') is not False or
            info.get('full_name', '').lower() != repo.lower()):
        raise ValueError('Expected a public GitHub repository')
    return repository(info['full_name'])


@dataclass(frozen=True)
class Source:
    repo: str
    channel: str
    image: str
    managed: bool = False

    def __post_init__(self):
        repository(self.repo)
        if self.channel not in ('testing', 'stable'):
            raise ValueError('Unknown update channel')
        version_key(self.image)


@dataclass(frozen=True)
class Release:
    version: str
    url: str
    checksum: bool


def select(source, releases):
    """Select by ISO revision, independent of os-release and GitHub's 'latest' label."""
    if not isinstance(releases, list):
        raise ValueError('Unexpected GitHub release list')
    best = None
    for item in releases:
        if not isinstance(item, dict) or item.get('draft') is not False or not item.get('published_at'):
            continue
        if source.channel == 'stable' and item.get('prerelease') is not False:
            continue
        if source.managed and source.channel == 'testing' and item.get('prerelease') is not True:
            continue
        tag = item.get('tag_name')
        if not isinstance(tag, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}', tag):
            continue
        assets = {a['name'] for a in item.get('assets', []) if isinstance(a, dict)
                  and isinstance(a.get('name'), str) and a.get('state') == 'uploaded'
                  and type(a.get('size')) is int and a['size'] > 0}
        for name in sorted(assets):
            match = ISO.fullmatch(name)
            if not match or not VERSION.fullmatch(match[1]):
                continue
            version = match[1]
            if source.channel == 'stable' and '-' in version:
                continue
            if best is None or version_key(version) > version_key(best.version):
                best = Release(version, f'https://github.com/{source.repo}/releases/tag/{tag}',
                               name + '.sha256' in assets or 'SHA256SUMS' in assets)
    return best


def latest(source):
    return select(source, api(source.repo, '/releases?per_page=50'))


def source():
    # The installer alone provisions the package channel. Personal preferences are ISO-only.
    managed = (TRUST / 'github').is_file() and not (TRUST / 'local-only').exists()
    if managed:
        return Source(*((TRUST / name).read_text().strip()
                        for name in ('github', 'channel', 'image')), managed=True)
    path = STATE / 'github.json'
    if path.is_file():
        data = json.loads(path.read_text())
        return Source(data['repo'], data['channel'], data['image'])
    if (TRUST / 'image').is_file() and not (STATE / 'iso-disabled').exists():
        return Source(PROJECT, (TRUST / 'channel').read_text().strip(),
                      (TRUST / 'image').read_text().strip())
    return None


def write_setting(name, data):
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', dir=STATE, delete=False) as handle:
        json.dump(data, handle)
        handle.write('\n')
    os.replace(handle.name, STATE / name)


def connect(repo, image, channel):
    if (TRUST / 'github').exists() and not (TRUST / 'local-only').exists():
        raise ValueError('The system already has a managed release source')
    config = Source(public_repo(repo), channel, image)
    write_setting('github.json', dict(repo=config.repo, image=image, channel=channel))
    (STATE / 'iso-disabled').unlink(missing_ok=True)
    return config


def newer(config, result):
    return result is not None and version_key(result.version) > version_key(config.image)


def notifications():
    return (STATE / 'notify-iso').is_file()


def set_notifications(enabled):
    if enabled:
        write_setting('notify-iso', True)
    else:
        (STATE / 'notify-iso').unlink(missing_ok=True)


def disconnect():
    write_setting('iso-disabled', True)
    (STATE / 'github.json').unlink(missing_ok=True)
    set_notifications(False)
    (STATE / 'iso-check.json').unlink(missing_ok=True)


def notify(config):
    if not config or not notifications() or Path('/run/archiso').exists():
        return
    marker = STATE / 'iso-check.json'
    previous = json.loads(marker.read_text()) if marker.is_file() else {}
    key = [config.repo, config.channel, config.image]
    if previous.get('key') != key:
        previous = {'key': key}
    if 0 <= time.time() - previous.get('checked', 0) < 86400:
        return
    result = latest(config)
    if newer(config, result) and previous.get('notified') != result.version:
        msg = {'ru': 'Доступен новый ISO', 'kk': 'Жаңа ISO қолжетімді'}.get(
            (os.getenv('LANGUAGE') or os.getenv('LANG', ''))[:2], 'New ISO available')
        subprocess.run(['/usr/bin/notify-send', '--app-name=tensaki Update', '--icon=tensakios',
                        'tensakiOS ' + result.version, msg + ' · tensaki Update'], check=True, timeout=8)
        previous['notified'] = result.version
    previous['checked'] = time.time()
    write_setting('iso-check.json', previous)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--connect', metavar='OWNER/REPO', help='Watch a public ISO feed only')
    group.add_argument('--disconnect', action='store_true', help='Remove personal ISO feed')
    group.add_argument('--notify', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--from-iso', metavar='VERSION')
    parser.add_argument('--channel', choices=('testing', 'stable'), default='testing')
    args = parser.parse_args()
    if args.notify:
        return notify(source())
    if args.disconnect:
        return disconnect()
    if args.connect:
        if not args.from_iso:
            parser.error('--connect requires --from-iso')
        config = connect(args.connect, args.from_iso, args.channel)
    elif args.from_iso:
        config = Source(PROJECT, args.channel, args.from_iso)
    else:
        config = source()
    if not config:
        parser.error('No GitHub source. Use --connect OWNER/REPO --from-iso VERSION')
    print(config.repo, config.channel, '· ISO', config.image)
    release = latest(config)
    if not release:
        print('No matching ISO in the 50 most recent releases.')
    else:
        print('New ISO' if newer(config, release) else 'Latest ISO', release.version, release.url)
        if not release.checksum:
            print('Missing SHA256. Do not use this ISO before verifying it.')


if __name__ == '__main__':
    if os.geteuid() == 0:
        sys.exit('Run as a normal user.')
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit(f'GitHub · {exc}')
