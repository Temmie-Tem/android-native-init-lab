"""Check the existing power policy on the original captures and CT1."""
from pathlib import Path

original=Path(__file__).resolve().parents[2]/'ct1/tests/phone.py'
old="(48,'122001')"
body=original.read_text()
assert body.count(old)==1
exec(compile(body.replace(old,old+",('ct1','134334')"),str(original),'exec'))
