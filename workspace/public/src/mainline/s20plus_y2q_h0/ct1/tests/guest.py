"""The server30 SSH ordering test must now refuse admission, even when dark."""
from pathlib import Path
import sys
tests=Path(__file__).resolve().parents[2]/'base_v1/tests'
sys.path.insert(0,str(tests))
file=tests/'guest.py'
code=file.read_text()
if sys.argv[2]=='ssh':
    old="script += 'panel admit\\nrefuse panel admit\\nheartbeat\\n'"
    assert code.count(old)==1
    code=code.replace(old,"script += 'refuse panel admit\\nrefuse heartbeat\\nct1-read\\n'")
exec(compile(code,str(file),'exec'),dict(__file__=str(file),__name__='__main__'))
