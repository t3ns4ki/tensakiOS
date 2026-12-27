#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Provision a production image, prepare offline signatures and deploy a verified channel."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess as sp
import sys
import tarfile
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / 'apps'))
from releases import PROJECT, Source, public_repo, repository, version_key

OUT = BASE / 'out'
if os.environ.get('TENSAKIOS_BETA') == '1': OUT = OUT / 'beta'
TRUST = OUT / 'trust'
LOCAL_KEY = '53D92CA9F2058D01493E4F032E3B8517BDBFC0DE'
DB = ('tensakios.db', 'tensakios.files')
PKG = re.compile(r'[a-z0-9_@][a-zA-Z0-9@+_.:-]*\.pkg\.tar\.zst')
MAX_FILE = 95 * 1024**2
MAX_TAR = 512 * 1024**2


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def fingerprint(value):
    require(re.fullmatch('[A-F0-9]{40}', value) and value != LOCAL_KEY,
            'Expected a permanent, independently verified signing fingerprint')
    return value


def production(trust):
    require(not (trust / 'local-only').exists(), 'Local test builds cannot use a public channel')
    signer = fingerprint(os.environ['SIGNER'])
    require(signer == (trust / 'signer').read_text().strip(), 'Signer mismatch')
    image = re.search(r'^iso_version=(\S+)$', (BASE / 'archiso/profiledef.sh').read_text(), re.M)[1]
    source = Source(os.environ['TENSAKIOS_GITHUB'], (trust / 'channel').read_text().strip(), image)
    require(source.channel != 'stable' or '-' not in image, 'Use testing for preview images')
    return source, signer


def configure(trust):
    source, _ = production(trust)
    require((trust / 'image').read_text().strip() == source.image, 'Image mismatch')
    require(public_repo(source.repo) == source.repo, 'Use canonical GitHub owner/repository casing')
    config = (BASE / 'archiso/pacman.conf').read_text().rstrip()
    server = f'https://raw.githubusercontent.com/{source.repo}/pacman-{source.channel}/$arch'
    server += f'\nServer = https://cdn.jsdelivr.net/gh/{source.repo}@pacman-{source.channel}/$arch'
    (trust / 'installed.conf').write_text(
        config + '\n[tensakios]\nSigLevel = Required DatabaseRequired TrustedOnly\nServer = ' + server + '\n')
    (trust / 'github').write_text(source.repo + '\n')


def filenames(source):
    return (f'tensakiOS-{source.image}-x86_64.iso',
            f'tensakios-{source.channel}-{source.image}-x86_64.tar')


def origin(source, signer):
    iso, _ = filenames(source)
    database = OUT / 'repository' / source.channel / 'x86_64' / 'tensakios.db'
    checksum = (OUT / (iso + '.sha256')).read_text().split()
    require(len(checksum) == 2 and checksum[1] == iso and re.fullmatch('[a-f0-9]{64}', checksum[0]),
            'Missing image checksum')
    return dict(repository=source.repo, channel=source.channel, signer=signer,
                image=source.image, iso=checksum[0], database=sha(database))


def record(trust):
    source, signer = production(trust)
    require((trust / 'github').read_text().strip() == source.repo, 'Unconfigured ISO')
    iso, _ = filenames(source)
    with (OUT / (iso + '.origin')).open('x') as stream:
        json.dump(origin(source, signer), stream, indent=2)


def files(directory):
    for name in [*DB, *sorted(p.name for p in directory.glob('*.pkg.tar.zst'))]:
        require(name in DB or PKG.fullmatch(name), 'Unexpected package name')
        for suffix in ('', '.sig'):
            path = directory / (name + suffix)
            require(path.resolve().parent == directory.resolve() and path.is_file()
                    and 0 < path.stat().st_size <= MAX_FILE, 'Invalid file ' + name)
            yield path


def sums(iso, digest, archive):
    return f'{digest}  {iso}\n{sha(archive)}  {archive.name}\n'


def pack():
    source, signer = production(TRUST)
    iso, tar = filenames(source)
    facts = origin(source, signer)
    require(json.loads((OUT / (iso + '.origin')).read_text()) == facts,
            'This ISO was not built for the selected repository and package database')
    require(sha(OUT / iso) == facts['iso'], 'ISO checksum mismatch')
    directory = OUT / 'repository' / source.channel / 'x86_64'
    sp.run([BASE / 'repository/verify', directory, signer, TRUST / 'repo.asc'], check=True)
    dest = Path(tempfile.mkdtemp(dir=OUT, prefix='github-' + source.image + '-'))
    # Export only the pinned public certificate. No private key enters the upload directory.
    key = dest / 'repo.asc'
    with key.open('xb') as stream:
        sp.run(['gpg', '--batch', '--armor', '--export-options', 'export-minimal',
                '--export', signer], stdout=stream, check=True)
    require(key.read_bytes().startswith(b'-----BEGIN PGP PUBLIC KEY BLOCK-----'), 'Public key missing')
    archive = dest / tar
    with tarfile.open(archive, 'x') as bundle:
        for path in files(directory):
            entry = tarfile.TarInfo(path.name)
            entry.size = path.stat().st_size
            with path.open('rb') as stream:
                bundle.addfile(entry, stream)
    require(archive.stat().st_size <= MAX_TAR, 'Package archive too large')
    manifest = dest / 'SHA256SUMS'
    manifest.write_text(sums(iso, facts['iso'], archive))
    sp.run(['gpg', '--local-user', signer, '--detach-sign', manifest], check=True)
    check_signature(dest, signer)
    print('Local files only. No upload performed.')
    print(OUT / iso, dest, sep='\n')


def check_signature(directory, signer):
    with tempfile.TemporaryDirectory() as tmp:
        ring = Path(tmp) / 'public.gpg'
        sp.run(['gpg', '--batch', '--dearmor', '-o', ring, directory / 'repo.asc'], check=True)
        status = sp.check_output(['gpgv', '--keyring', ring, '--status-fd', '1',
                                  directory / 'SHA256SUMS.sig', directory / 'SHA256SUMS'], text=True)
    valid = [line.split() for line in status.splitlines() if line.startswith('[GNUPG:] VALIDSIG ')]
    require(len(valid) == 1 and valid[0][-1] == fingerprint(signer), 'Untrusted manifest signer')


def draft(directory):
    """Explicit future upload only. Never edit an existing draft, tag or published release."""
    source, signer = production(TRUST)
    require(source.repo == PROJECT and public_repo(source.repo) == source.repo,
            'Unexpected release destination')
    iso, tar = filenames(source)
    facts = origin(source, signer)
    require(json.loads((OUT / (iso + '.origin')).read_text()) == facts, 'Unknown image origin')
    directory = directory.resolve(strict=True)
    paths = [OUT / iso, directory / tar, directory / 'SHA256SUMS',
             directory / 'SHA256SUMS.sig', directory / 'repo.asc']
    require(all(p.is_file() and not p.is_symlink() for p in paths), 'Expected five regular files')
    require(paths[-1].read_bytes() == (TRUST / 'repo.asc').read_bytes(), 'Public key changed')
    check_signature(directory, signer)
    require(sha(paths[0]) == facts['iso'] and
            paths[2].read_bytes() == sums(iso, facts['iso'], paths[1]).encode(), 'Release bytes changed')
    tag = 'v' + source.image
    repo = source.repo
    for endpoint, field in [('releases', 'tag_name'), ('tags', 'name')]:
        names = sp.check_output(['gh', 'api', '--paginate', f'repos/{repo}/{endpoint}?per_page=100',
                                 '--jq', '.[].' + field], text=True)
        require(tag not in names.splitlines(), 'Version already exists. No files replaced.')
    command = ['gh', 'release', 'create', tag, '--repo', repo, '--draft',
               '--title', 'tensakiOS ' + source.image, '--notes',
               f'tensakiOS · x86_64 · {source.channel}\n\nVerify SHA256SUMS.sig before using the ISO.']
    if source.channel == 'testing':
        command.append('--prerelease')
    print(repo, tag, *paths, sep='\n')
    require(sys.stdin.isatty() and input('Type the tag to upload this draft > ') == tag, 'Cancelled')
    sp.run([*command, *paths], check=True)


def unpack(archive, target):
    require(archive.stat().st_size <= MAX_TAR, 'Archive too large')
    target.mkdir()
    remaining = MAX_TAR
    with tarfile.open(archive, 'r:') as bundle:
        for entry in bundle:
            base = entry.name.removesuffix('.sig')
            require(entry.isreg() and (base in DB or PKG.fullmatch(base))
                    and 0 < entry.size <= min(MAX_FILE, remaining), 'Unsafe archive member')
            remaining -= entry.size
            with bundle.extractfile(entry) as src, (target / entry.name).open('xb') as dest:
                shutil.copyfileobj(src, dest)
    require(set(target.iterdir()) == set(files(target)), 'Incomplete or extra archive entries')


def release_source(repo, release):
    require(release.get('draft') is False and release.get('published_at')
            and type(release.get('prerelease')) is bool, 'Release not published')
    tag = release['tag_name']
    require(tag.startswith('v'), 'Expected a version tag vVERSION')
    source = Source(repo, 'testing' if release['prerelease'] else 'stable', tag[1:])
    require(source.channel != 'stable' or '-' not in source.image, 'Preview ISO marked stable')
    return source


def verify_release(source, release, signer, temp):
    iso, tar = filenames(source)
    assets = {a['name']: a for a in release['assets'] if a['state'] == 'uploaded' and a['size'] > 0}
    require({iso, tar, 'SHA256SUMS', 'SHA256SUMS.sig', 'repo.asc'} <= assets.keys(),
            'Missing signed release assets')
    digest = assets[iso]['digest']
    require(re.fullmatch('sha256:[a-f0-9]{64}', digest or ''), 'No GitHub SHA256 for the ISO')
    for name, limit in [('repo.asc', 262144), ('SHA256SUMS', 4096), ('SHA256SUMS.sig', 65536),
                        (tar, MAX_TAR)]:
        asset = assets[name]
        require(asset['size'] <= limit and type(asset['id']) is int, 'Invalid release asset')
        with (temp / name).open('xb') as stream:
            sp.run(['gh', 'api', '-H', 'Accept: application/octet-stream',
                    f"repos/{source.repo}/releases/assets/{asset['id']}"], stdout=stream, check=True)
        require((temp / name).stat().st_size == asset['size'], 'Truncated release asset')
    check_signature(temp, signer)
    expected = sums(iso, digest[7:], temp / tar)
    require((temp / 'SHA256SUMS').read_bytes() == expected.encode(), 'Release digest mismatch')
    mirror = temp / 'mirror'
    mirror.mkdir()
    unpack(temp / tar, mirror / 'x86_64')
    sp.run([BASE / 'repository/verify', mirror / 'x86_64', signer, temp / 'repo.asc'], check=True)
    return mirror


def publish(source, mirror):
    # A new, isolated Git index. Keep old packages reachable for readers with cached databases.
    branch = 'pacman-' + source.channel
    ref = 'refs/heads/' + branch

    def git(*args, check=True):
        return sp.run(['git', '-c', 'credential.https://github.com.helper=!gh auth git-credential',
                       *args], cwd=mirror, check=check, text=True, stdout=sp.PIPE)

    git('init', '--initial-branch', branch)
    git('remote', 'add', 'origin', 'https://github.com/' + source.repo + '.git')
    result = git('ls-remote', '--exit-code', '--heads', 'origin', ref, check=False)
    require(result.returncode in (0, 2), 'Cannot inspect channel branch')
    if result.returncode == 0:
        git('fetch', '--depth=1', '--no-tags', 'origin', ref)
        previous = git('show', 'FETCH_HEAD:version').stdout.strip()
        require(version_key(source.image) > version_key(previous), 'Duplicate or older snapshot')
        git('update-ref', ref, 'FETCH_HEAD')
        git('read-tree', 'FETCH_HEAD')
        # An identical filename must also work against cached copies of the old DB.
        for path in (mirror / 'x86_64').glob('*.pkg.tar.zst'):
            old = git('ls-tree', 'FETCH_HEAD', '--', str(path.relative_to(mirror))).stdout
            if old:
                require(old.split()[2] == git('hash-object', str(path)).stdout.strip(),
                        'Package bytes changed without a revision bump: ' + path.name)
    (mirror / 'version').write_text(source.image + '\n')
    # Explicit paths only. Never stage the checkout, the ISO, or the signing directory.
    git('add', '-f', '--', 'version', *sorted(str(p.relative_to(mirror)) for p in (mirror/'x86_64').iterdir()))
    git('-c', 'user.name=github-actions[bot]', '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com',
        'commit', '-m', f'tensakiOS {source.image} · {source.channel}')
    git('push', 'origin', 'HEAD:' + ref)


def deploy():
    require(os.environ.get('GITHUB_ACTIONS') == 'true' and os.environ.get('GITHUB_EVENT_NAME') == 'release',
            'Only a published GitHub release may update a mirror')
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    repo = repository(os.environ['GITHUB_REPOSITORY'])
    require(event['action'] == 'published' and event['repository']['private'] is False
            and event['repository']['full_name'] == repo, 'Wrong repository or event')
    signer = fingerprint(os.environ['SIGNER'])
    release_id = event['release']['id']
    require(type(release_id) is int, 'Invalid release')
    release = json.loads(sp.check_output(['gh', 'api', f'repos/{repo}/releases/{release_id}']))
    source = release_source(repo, release)
    require(release['tag_name'] == event['release']['tag_name'], 'Release tag changed')
    with tempfile.TemporaryDirectory() as tmp:
        mirror = verify_release(source, release, signer, Path(tmp))
        publish(source, mirror)


if __name__ == '__main__':
    os.chdir(BASE)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for fn in (configure, record, pack, draft, deploy):
        command = commands.add_parser(fn.__name__)
        command.set_defaults(fn=fn)
        if fn in (configure, record):
            command.add_argument('trust', type=Path)
        if fn is draft:
            command.add_argument('directory', type=Path)
    args = vars(parser.parse_args())
    try:
        args.pop('fn')(**args)
    except (KeyError, OSError, ValueError, sp.CalledProcessError, tarfile.TarError) as exc:
        sys.exit(f'GitHub · {exc}')
