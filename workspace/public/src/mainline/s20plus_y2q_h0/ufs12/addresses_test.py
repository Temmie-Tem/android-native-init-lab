"""Show the address audit rejects the U4 source and accepts U5."""
from pathlib import Path
import shutil
import sys

from addresses import check

root = Path(__file__).resolve().parents[5]/'private/analysis'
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
tmp = u5/'tmp/addr-mut'
shutil.rmtree(tmp, ignore_errors=True)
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
shutil.rmtree(tmp)
print('ADDRESS CHECK PASS')
