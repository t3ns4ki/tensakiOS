#!/usr/bin/env python3
"""Generate reviewable upstream diffs; never open a ticket or push a branch."""
from pathlib import Path
import difflib,sys
ff,hy=map(Path,sys.argv[1:])
art=Path("branding/ascii/normal.txt").read_text()
assert 0<len(art.splitlines())<20 and max(map(len,art.splitlines()))<50 and art.isascii()
assert all(line.rstrip()==line and line.isprintable() for line in art.splitlines())
assert art.endswith("\n") and "$" not in art
def diff(path,before,after):
    assert before!=after
    return ''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='a/'+path if before else '/dev/null',tofile='b/'+path))
def insert(root,path,anchor,snippet):
    text=(root/path).read_text()
    assert "tensakios" not in text.lower() and text.count(anchor)==1
    return diff(path,text,text.replace(anchor,snippet+anchor,1))
patch=insert(ff,'src/logo/ascii/t.inc','    #ifdef FASTFETCH_DATATEXT_LOGO_TILEOS\n','''    #ifdef FASTFETCH_DATATEXT_LOGO_TENSAKIOS
    // tensakiOS
    {
        .names = { "tensakiOS" },
        .lines = FASTFETCH_DATATEXT_LOGO_TENSAKIOS,
        .colors = {
            FF_COLOR_FG_DEFAULT,
        },
    },
    #endif
''')
patch+=diff("src/logo/ascii/t/tensakios.txt","",'$1'+art)
changelog=(ff/'CHANGELOG.md').read_text()
anchor=changelog.index('\n# ',1)
patch+=diff('CHANGELOG.md',changelog,changelog[:anchor]+'\nLogos:\n* Added the tensakiOS logo\n'+changelog[anchor:])
Path('upstream/fastfetch/tensakios.patch').write_text(patch)
patch=insert(hy,'neofetch','        "Maui"*)\n','''        "tensakiOS"* | "tensakios"*)
            set_colors fg
            read -rd '' ascii_data <<'EOF'
${c1}'''+art+'''EOF
        ;;

''')
Path("upstream/hyfetch/tensakios.patch").write_text(patch)
