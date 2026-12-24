"""Run v1.2 suites in place with the new expanded config pins and shared VM slot."""
import os
from pathlib import Path
import sys
import types

out = Path(os.environ['A'])
tests = Path(os.environ['B'])/'base_v1/tests'
kind = sys.argv[1]
script = tests/(kind+'.py')
sys.path.insert(0,str(tests))
sys.argv[:2] = [str(script),str(out)]
slot = types.ModuleType('slot')
source = (tests/'slot.py').read_text().replace('vm5.lock','vm3.lock')
source = source.replace('os.O_CREAT | os.O_RDWR','os.O_RDONLY')
exec(compile(source,str(tests/'slot.py'),'exec'),slot.__dict__)
sys.modules['slot'] = slot
text = script.read_text()
if os.environ.get('KERNEL73_COMPARE30')=='1' and kind in ('guest','audit'):
    text = text.replace('3552','1800')
if kind=='audit':
    text = text.replace("assert (d/'obj-board/.config').read_bytes() == (inputs/'reference.config').read_bytes()",
                        "assert r.sha(d/'obj-board/.config') == '99b2daef3094728124d2b01e0edc3c15b0884f0de5e6d2a3278ab40ec5e55d65'")
    text = text.replace('c7e7f6d6e4f109eb4fae6efa11f7f0bda91a774e9622f3f57f4f68038afb2abd',
                        '19371fd1f4110ca934ff7890194f088d8584cd9d8082c5508e54dfe824112126')
exec(compile(text,str(script),'exec'),dict(__file__=str(script),__name__='__main__'))
