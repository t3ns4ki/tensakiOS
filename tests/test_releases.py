"""Offline fixtures for a separate runner. No GitHub, signing, package or disk commands."""
import io
import json
from pathlib import Path
import runpy
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'apps'))
import releases as r
gh = runpy.run_path(str(BASE / 'repository/github.py'))
migrate = runpy.run_path(str(BASE / 'scripts/connect-installed'))
PREVIEW = r.Source('owner/repository', 'testing', '0.1-alpha2')
STABLE = r.Source(PREVIEW.repo, 'stable', '0.1')


def item(version, preview=True):
    asset = f'tensakiOS-{version}-x86_64.iso'
    return dict(draft=False, published_at='2026-12-19', prerelease=preview,
                tag_name='v' + version,
                assets=[dict(name=asset + ext, state='uploaded', size=128)
                        for ext in ('', '.sha256')])


class Discovery(unittest.TestCase):
    def test_numeric_versions_not_text_or_version_id(self):
        order = ['0.1-alpha', '0.1-alpha2', '0.1-alpha10', '0.1-beta', '0.1-rc1',
                 '0.1', '0.1.1', '0.2', '0.10', '1.0']
        self.assertEqual(sorted(reversed(order), key=r.version_key), order)
        self.assertEqual(r.version_key('0.1-alpha.2'), r.version_key('0.1-alpha2'))
        self.assertEqual(r.version_key('0.1'), r.version_key('0.1.0'))

    def test_release_is_not_a_package_transaction(self):
        latest = r.select(PREVIEW, [item('0.1-alpha10'), item('0.1-alpha3')])
        self.assertTrue(r.newer(PREVIEW, latest))
        self.assertTrue(latest.checksum)
        self.assertTrue(latest.url.endswith('/releases/tag/v0.1-alpha10'))
        for version in ('0.1-alpha', '0.1-alpha2'):
            self.assertFalse(r.newer(PREVIEW, r.select(PREVIEW, [item(version)])))

    def test_filters(self):
        bad_tag = dict(item('5.0'), tag_name='../bad')
        draft = dict(item('6.0'), draft=True)
        other = item('7.0')
        other['assets'][0]['name'] = 'tensakiOS-7.0-aarch64.iso'
        empty = item('8.0')
        empty['assets'][0]['size'] = 0
        uploading = item('9.0')
        uploading['assets'][0]['state'] = 'new'
        self.assertIsNone(r.select(PREVIEW, [draft, bad_tag, empty, other, uploading]))
        data = [item('2.0'), item('1.2-rc3', False), item('1.0', False)]
        self.assertEqual(r.select(STABLE, data).version, '1.0')
        self.assertEqual(r.select(PREVIEW, data).version, '2.0')

    def test_no_untrusted_urls(self):
        for bad in ('', 'a/..', 'a/.', 'a/b.git', 'https://example.invalid/x/y', 'a/b?x', 'a/b\nServer=bad'):
            with self.assertRaises(ValueError):
                r.repository(bad)
        obj = item('0.2')
        obj.update(html_url='file:///tmp/untrusted')
        obj['assets'] = [dict(obj['assets'][0], browser_download_url='file:///tmp/untrusted')]
        found = r.select(PREVIEW, [obj])
        self.assertFalse(found.checksum)
        self.assertEqual(found.url, 'https://github.com/' + PREVIEW.repo + '/releases/tag/v0.2')

    def test_personal_feed_never_changes_trust(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(r, 'STATE', Path(tmp) / 'config'), \
                patch.object(r, 'TRUST', Path(tmp) / 'trust'), patch.object(r, 'public_repo', side_effect=str):
            self.assertIsNone(r.source())
            r.connect(PREVIEW.repo, PREVIEW.image, PREVIEW.channel)
            self.assertFalse(r.source().managed)
            self.assertFalse(r.notifications())
            r.TRUST.mkdir()
            for key, value in [('github', 'other/repository'), ('image', '1.0'), ('channel', 'stable')]:
                (r.TRUST / key).write_text(value)
            self.assertTrue(r.source().managed)
            with self.assertRaises(ValueError):
                r.connect(PREVIEW.repo, PREVIEW.image, PREVIEW.channel)
            (r.TRUST / 'local-only').touch()
            self.assertFalse(r.source().managed)
            r.disconnect()
            self.assertIsNone(r.source())
            (r.STATE / 'iso-disabled').unlink()
            self.assertEqual(r.source().repo, 't3ns4ki/tensakiOS')
            self.assertFalse(r.source().managed)

    def test_notifications_are_opt_in_and_throttled(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(r, 'STATE', Path(tmp)), \
                patch.object(r, 'latest', return_value=r.select(PREVIEW, [item('0.2')])) as get, \
                patch.object(r.subprocess, 'run') as call:
            r.notify(PREVIEW)
            get.assert_not_called()
            r.set_notifications(True)
            r.notify(PREVIEW)
            r.notify(PREVIEW)
            get.assert_called_once()
            call.assert_called_once()
            marker = r.STATE / 'iso-check.json'
            previous = json.loads(marker.read_text())
            previous['checked'] = 0
            marker.write_text(json.dumps(previous))
            r.notify(PREVIEW)
            self.assertEqual(get.call_count, 2)
            call.assert_called_once()


class Publication(unittest.TestCase):
    def test_channels_and_test_key(self):
        self.assertEqual(gh['release_source'](PREVIEW.repo, item('0.1-alpha2')), PREVIEW)
        self.assertEqual(gh['release_source'](PREVIEW.repo, item('0.1', False)), STABLE)
        with self.assertRaises(ValueError):
            gh['release_source'](PREVIEW.repo, item('0.1-alpha2', False))
        with self.assertRaises(ValueError):
            gh['fingerprint'](gh['LOCAL_KEY'])
        managed = r.Source(PREVIEW.repo, 'testing', PREVIEW.image, managed=True)
        self.assertIsNone(r.select(managed, [item('1.0', False)]))
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'local-only').touch()
            with self.assertRaises(ValueError):
                gh['production'](Path(tmp))

    def test_missing_signature_never_advances_channel(self):
        release = item(PREVIEW.image)
        release['assets'][0]['digest'] = 'sha256:' + 'a' * 64
        for name in ('repo.asc', 'SHA256SUMS', gh['filenames'](PREVIEW)[1]):
            release['assets'].append(dict(name=name, state='uploaded', size=15))
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, 'Missing signed'):
                gh['verify_release'](PREVIEW, release, 'B' * 40, Path(tmp))
            self.assertFalse((Path(tmp) / 'mirror').exists())

    def test_wrong_signer_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, patch('subprocess.run'), \
                patch('subprocess.check_output', return_value='[GNUPG:] VALIDSIG ' + 'B' * 40 + ' 1 ' + 'C' * 40):
            with self.assertRaisesRegex(ValueError, 'signer'):
                gh['check_signature'](Path(tmp), 'A' * 40)

    def test_archive_rejects_unknown_paths_and_links(self):
        cases = [('../bad', tarfile.REGTYPE), ('/bad', tarfile.REGTYPE),
                 ('repo.asc', tarfile.REGTYPE), ('tensakios.db', tarfile.SYMTYPE)]
        for name, kind in cases:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                with tarfile.open(root / 'data.tar', 'w') as stream:
                    member = tarfile.TarInfo(name)
                    member.size, member.type = 1, kind
                    stream.addfile(member, io.BytesIO(b'x'))
                with self.assertRaisesRegex(ValueError, 'Unsafe'):
                    gh['unpack'](root / 'data.tar', root / 'mirror')

    def test_migration_limit(self):
        conf = '[tensakios]\nSigLevel = Required DatabaseRequired TrustedOnly\n' + migrate['LOCAL'] + '\n'
        result, server = migrate['target'](conf, PREVIEW.repo)
        self.assertTrue(server.endswith('/pacman-testing'))
        self.assertTrue(result.endswith('Server = ' + server + '/$arch\n'))
        for unknown in (result, conf + 'more\n', conf.replace('DatabaseRequired', 'DatabaseOptional')):
            with self.assertRaises(ValueError):
                migrate['target'](unknown, PREVIEW.repo)
        data = '%FILENAME%\npkg\n\n%NAME%\ntensakios-update\n\n%BASE%\nx\n\n%VERSION%\n0.1-2\n'
        self.assertEqual(migrate['versions'](data), {'tensakios-update': '0.1-2'})


if __name__ == '__main__':
    unittest.main()
