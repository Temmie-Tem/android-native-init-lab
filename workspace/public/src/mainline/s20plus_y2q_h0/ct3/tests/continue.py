"""Run the actual command loop on a diagnostic longer than the tail window."""
from pathlib import Path
import subprocess as sp
import tempfile

src=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as work:
    base=Path(work)
    (base/'ct-step').write_text("""#!/bin/sh
case "$1" in
update)
    i=1
    while test "$i" -le 22; do echo "test-line-$i"; i=$((i+1)); done
    exit 100 ;;
sudo) echo "sudo unavailable"; exit 42 ;;
before) echo "record absent"; exit 77 ;;
esac
""")
    (base/'ct-step').chmod(0o700)
    s=(src/'inside').read_text()
    for old,new in [('/report','report'),('/run/command.log','command.log'),('/ct-step','./ct-step'),
                    ('/inside.log','inside.log'),('/fixture','fixture'),('/failures','failures'),
                    ('exec sleep 555','exit 0')]:
        assert old in s
        s=s.replace(old,new)
    for stage in ('second','third'):
        sp.run(['/bin/sh','-c',s,'inside',stage],check=True,cwd=work,timeout=8)
        report=(base/'report').read_text()
        errors=(base/'failures').read_text()
        assert 'done='+stage in report
        assert errors.split("check=update value=100 limit=0\n",1)[1].splitlines()[:15]==['  test-line-'+str(i) for i in range(8,23)]
        assert 'test-line-7\n' not in errors and 'sudo unavailable' in errors
        if stage=='second':
            for value in ('FAIL update value=100','FAIL sudo value=42','FAIL before value=77',
                          'PASS tree','PASS journal','PASS dns'):
                assert value in report
        else:
            assert 'PASS app_return' in report and 'PASS throughput' in report
print('multiple independent failures, 15-line tail and persistence across restart passed')
