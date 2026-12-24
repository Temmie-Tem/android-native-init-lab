"""Re-run the unchanged gauge check on the earlier runs and the container trials."""
from pathlib import Path
original=Path(__file__).resolve().parents[2]/'ct1/tests/phone.py'
marker="(48,'122001')"
body=original.read_text()
assert body.count(marker)==1
exec(compile(body.replace(marker,marker+",('ct1','134334'),('ct2','141529'),('ct3','150940')"),str(original),'exec'))
