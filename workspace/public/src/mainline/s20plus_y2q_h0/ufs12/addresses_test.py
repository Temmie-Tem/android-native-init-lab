"""Reject U4 and both out-of-range cases, check the selected successor."""
from pathlib import Path
import os
import tempfile
import sys

from addresses import check

root = Path(__file__).resolve().parents[5]/'private/analysis'
if not (root/'s20-u5').is_dir() and os.environ.get('Y2Q_U4_U5_ROOT'):
    root = Path(os.environ['Y2Q_U4_U5_ROOT'])  # another worktree that holds the retained U4 and U5 trees
u4, u5 = root/'s20-u4', root/'s20-u5'
assert __debug__ and u5.is_dir()
try:
    check(u4/'retained/board', u4/'candidate/board.dtb', quiet=True)
except AssertionError as err:
    text = str(err)
    assert text.count('\n') == 2 and '0x1077000' in text and '0x108c000' in text, text
    print('U4 rejected:', *text.splitlines()[1:], sep='\n  ')
else:
    raise SystemExit('U4 source was accepted')
print(len(check(u5/'linux-board', u5/'candidate/board.dtb', quiet=True)), 'U5 literal mappings accepted (0 expected, 3 allowlisted)')
# An offset past a DT-owned mapping must fail too.
if sys.argv[1:]:
    u6 = Path(sys.argv[1]).resolve(strict=True)
    assert u6.parent == Path(__file__).resolve().parents[5]/'private/analysis' and u6.name in ('s20-u6','s20-u7c','s20-u7w','s20-u6b','s20-u7bc','s20-u7bw','s20-u6c','s20-u7cc','s20-u7cw','s20-u8','s20-u9','s20-c1')
    assert not check(u6/'linux-board',u6/'candidate/board.dtb',quiet=True)
    print(u6.name,'accepted')
else:
    u6 = u5
sandbox = tempfile.TemporaryDirectory(dir=u6/'tmp')
tmp = Path(sandbox.name)
(tmp/'init').mkdir(parents=True)
(tmp/'init/y2q-x.c').write_text('void f(void){ void __iomem *q = ioremap(0x1d87000, 0x1000); readl(q+0xffe); }\n')
try:
    check(tmp, u5/'candidate/board.dtb', quiet=True)
except AssertionError as err:
    assert 'exceeds mapped size' in str(err)
    print('offset past mapping rejected')
else:
    raise SystemExit('offset mutation accepted')
(tmp/'init/y2q-x.c').write_text('void f(void){ ioremap(0x1d87000, 0x2000); }\n')
try:
    check(tmp, u5/'candidate/board.dtb', quiet=True)
except AssertionError as err:
    assert 'outside every DT reg range' in str(err)
    print('mapping larger than the DT range rejected')
else:
    raise SystemExit('size mutation accepted')
sandbox.cleanup()
print('ADDRESS CHECK PASS')
