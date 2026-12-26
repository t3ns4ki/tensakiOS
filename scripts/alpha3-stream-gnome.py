#!/usr/bin/env python3
"""Store large, immutable staged files as SquashFS inputs backed by the verified archives."""
import hashlib,os,re,shlex,subprocess as sp,stat
from pathlib import Path as P
os.chdir(P(__file__).resolve().parents[1])
w=P('.build/a3').resolve()
root=w/'root'
assert not root.is_symlink() and (root/'usr/bin/gnome-session').is_file()
archives={P(row).name:P(row) for row in (w/'gnome-files').read_text().splitlines()}
stream=w/'large.pf'
done=set()
if stream.exists():
    done={row.split(' ')[0] for row in stream.read_text().splitlines()}
total=0
with stream.open('a') as dest:
    for line in (w/'gnome-set').read_text().splitlines():
        n,v,f=line.split()
        if f not in archives:continue
        for item in (root/f'var/lib/pacman/local/{n}-{v}/files').read_text().splitlines():
            if not re.fullmatch('usr/[a-zA-Z0-9_+.@/-]+',item) or item.endswith('/') or '..' in P(item).parts:continue
            src=root/item
            if not src.is_file() or src.is_symlink() or src.resolve()!=src:continue
            st=src.stat()
            if st.st_size<850000 or st.st_nlink!=1 or st.st_mode&0o7000:continue
            cmd=['bsdtar','-xOf',str(archives[f]),item]
            with sp.Popen(cmd,stdout=sp.PIPE) as proc,src.open('rb') as original:
                if hashlib.file_digest(original,'sha256').digest()!=hashlib.file_digest(proc.stdout,'sha256').digest() or proc.wait():raise ValueError(item)
            if item not in done:
                print(item,'f',format(stat.S_IMODE(st.st_mode),'o'),'0 0',shlex.join(cmd),file=dest,flush=True)
                os.fsync(dest.fileno())
            src.unlink()
            total+=st.st_size
print('Verified and streamed archive-backed files, MiB:',total//1048576)
