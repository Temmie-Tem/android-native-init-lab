"""Modify only the retained RC0-owned host and its single endpoint."""
from pathlib import Path
import subprocess as sp

def board(f):
    def read(*args):
        return sp.check_output(['fdtget',*args],text=True).split()
    def put(*args):
        sp.run(['fdtput',*args],check=True)
    rc, = ['/soc/'+n for n in read('-l',f,'/soc')
           if n.startswith('pcie@') and 'samsung,y2q-rc0-id-only' in read('-p',f,'/soc/'+n)]
    port = rc+'/pcie@0'
    ep = port+'/wifi@0'
    assert read(f,ep,'compatible')==['pci14e4,4475']
    assert read(f,rc,'wlan-enable-supply')==read(f,port,'wlan-enable-supply')
    put('-d',f,rc,'samsung,y2q-rc0-id-only')
    put(f,rc,'samsung,y2q-station')
    put('-d',f,port,'wlan-enable-supply')
    for prop in ['interrupt-parent','interrupts','interrupt-names','pinctrl-0','pinctrl-names']:
        put('-d',f,ep,prop)
    for node in (port,ep):
        put('-ts',f,node,'status','okay')
