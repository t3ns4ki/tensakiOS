"""Offline failures the Live page and keyring job must agree on."""
from pathlib import Path
from io import BytesIO
from urllib.error import HTTPError
import runpy, unittest

ROOT=Path('archiso/airootfs')
M=runpy.run_path(str(ROOT/'usr/local/bin/tensaki-mirrors'))
LIST=(ROOT/'etc/pacman.d/mirrorlist').read_text().splitlines()

class Response(BytesIO):
    status=200
    headers={'Date':'Wed, 23 Dec 2026 06:00:00 GMT'}
    def __init__(self,url,data=b'\x1f\x8b1234'):
        super().__init__(data)
        self.url=url

class Mirrors(unittest.TestCase):
    def test_get_404_after_successful_core(self):
        calls=[]
        def get(req,timeout):
            calls.append(req.full_url)
            self.assertEqual(req.get_method(),'GET')
            if len(calls)==2:raise HTTPError(req.full_url,404,'Not found',{},None)
            return Response(req.full_url)
        server,stamp=M['select'](LIST,get)
        self.assertEqual(server,LIST[1])
        self.assertEqual([u.split('/')[-1] for u in calls],['core.db','extra.db']*2)
        self.assertGreater(stamp,0)
    def test_captive_portal_no_https_and_timeout(self):
        for failure in ('portal','http','timeout'):
            def get(req,timeout):
                if failure=='portal':return Response(req.full_url,b'<html>')
                if failure=='http':return Response('http://insecure.invalid')
                raise TimeoutError()
            with self.assertRaisesRegex(ValueError,'core . extra unavailable'):M['select'](LIST,get)
    def test_mirror_config(self):
        self.assertGreaterEqual(len(set(LIST)),3)
        self.assertTrue(all(line.startswith('Server = https://') for line in LIST))
        self.assertEqual(Path('archiso/pacman.conf').read_text().count('Include = /etc/pacman.d/mirrorlist'),2)
        for script in ['tensaki-live-tools','tensaki-prepare']:
            self.assertIn('/usr/local/bin/tensaki-mirrors',(ROOT/'usr/local/bin'/script).read_text())
