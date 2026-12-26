#!/usr/bin/env python3
"""Update only Live startup files in an unsquashfs -pf stream, without extracting a root."""
import sys,shutil
from pathlib import Path
names=('etc/profile.d/tensaki-live.sh','usr/local/bin/tensaki-live-session')
new={n.encode():(Path('archiso/airootfs')/n).read_bytes() for n in names}
src=sys.stdin.buffer
dst=sys.stdout.buffer
patches=[]
diff=0
while True:
    line=src.readline()
    if not line:raise ValueError('Truncated SquashFS metadata')
    if line==b'# START OF DATA - DO NOT MODIFY\n':
        dst.write(line)
        if src.read(2)!=b'#\n':raise ValueError('Unexpected PF data delimiter')
        dst.write(b'#\n')
        break
    fields=line.rstrip(b'\n').rsplit(b' ',8)
    if len(fields)==9 and fields[1]==b'R':
        name=fields[0]
        size,offset=map(int,fields[6:8])
        fields[7]=str(offset+diff).encode()
        if name in new:
            assert fields[8]==b'0'
            data=new.pop(name)
            patches.append((offset,size,data))
            fields[6]=str(len(data)).encode()
            diff+=len(data)-size
        line=b' '.join(fields)+b'\n'
    dst.write(line)
if new:raise ValueError('Missing startup script')
pos=0
for offset,size,data in patches:
    assert offset>=pos
    while pos<offset:
        buf=src.read(min(512*1024,offset-pos))
        if not buf:raise ValueError('Truncated SquashFS data')
        dst.write(buf)
        pos+=len(buf)
    if len(src.read(size))!=size:raise ValueError('Truncated startup script')
    dst.write(data)
    pos+=size
shutil.copyfileobj(src,dst,512*1024)
