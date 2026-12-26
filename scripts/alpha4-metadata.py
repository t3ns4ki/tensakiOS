#!/usr/bin/python3
"""Sanitize makepkg's absolute paths before signing. Normalize only paths and verified __FILE__ literals."""
import gzip, hashlib, io, pathlib, re, subprocess as sp, tarfile
P=pathlib.Path
import sys
folder=P(sys.argv[1] if len(sys.argv)>1 else '.build/a4/sign/out/packages')
for pkg in sorted(folder.glob('*.pkg.tar.zst')):
    buf=io.BytesIO(sp.check_output(['zstd','-qdc',pkg]))
    output=io.BytesIO()
    with tarfile.open(fileobj=buf,mode='r:') as src,tarfile.open(fileobj=output,mode='w:',format=tarfile.GNU_FORMAT) as dst:
        contents=src.extractfile('.BUILDINFO').read()
        clean=re.sub(rb'^(builddir|startdir) = /home/[^\n]+',rb'\1 = /build',contents,flags=re.M)
        assert not b'/home/' in clean
        replacements={}
        if pkg.name.startswith('quickshell-git-'):
            exe='usr/bin/quickshell'
            raw=src.extractfile(exe).read()
            prefix=str(P.cwd()).encode()
            # Preserve offsets. Only remap the compiler's NUL-terminated cpp diagnostics.
            assert raw.count(prefix)==len(re.findall(re.escape(prefix)+rb'/[^\x00]+?\.cpp\x00',raw))
            replacements[exe]=raw.replace(prefix,b'/usr/src/tensakios'.ljust(len(prefix),b'/'))
            assert len(raw)==len(replacements[exe])
        if clean==contents and not replacements:continue
        mtree=gzip.decompress(src.extractfile('.MTREE').read())
        old=hashlib.sha256(contents).hexdigest().encode()
        new=hashlib.sha256(clean).hexdigest().encode()
        assert mtree.count(old)==1
        mtree=mtree.replace(b'size='+str(len(contents)).encode()+b' sha256digest='+old,
                             b'size='+str(len(clean)).encode()+b' sha256digest='+new)
        assert new in mtree
        for key,data in replacements.items():
            entry=hashlib.sha256(src.extractfile(key).read()).hexdigest().encode()
            assert mtree.count(entry)==1
            mtree=mtree.replace(entry,hashlib.sha256(data).hexdigest().encode())
        for member in src:
            body=None
            if member.isfile():
                data=src.extractfile(member).read()
                if member.name=='.BUILDINFO':data=clean
                if member.name=='.MTREE':data=gzip.compress(mtree,mtime=0)
                data=replacements.get(member.name,data)
                assert str(P.cwd()).encode() not in data
                member.size=len(data)
                body=io.BytesIO(data)
            dst.addfile(member,body)
    tmp=pkg.with_suffix('.tmp')
    sp.run(['zstd','-T1','-q','-5','-o',tmp],input=output.getvalue(),check=True)
    tmp.replace(pkg)
    print('Prepared',pkg.name)
