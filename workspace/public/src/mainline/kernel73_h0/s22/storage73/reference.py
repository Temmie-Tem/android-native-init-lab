"""Reproduce both baseline modules, including original kernel warning paths."""
from paths73 import OLD,PRIVATE,X,check,digest
from modules import TWINS
from pathlib import Path
import shutil
import subprocess as sp
import tempfile

MOD72={'board':'c47aa3fab632277e4b07d9d2980b219bfca21695d7e851d78ab5b72fc311b42b',
       'pci':'2c9161101e0b4e7ce6a9639a76776c73beffe60c725d225fbb1b88e216429b66'}


def verify():
    ro=PRIVATE/'l2ro'
    for name,expected in MOD72.items():
        check(name,digest(OLD/'server7-image/modules'/(name+'.ko')),expected)
        with tempfile.TemporaryDirectory(dir=X) as t:
            dst=Path(t)/name
            shutil.copytree(TWINS/name,dst)
            # Only __FILE__ in the locally retained Linux headers has moved.
            sp.run(['make','-s','-j4','-C',ro/'src',f'O={ro}/kbuild',f'M={dst}',
                    f'KCFLAGS=-fmacro-prefix-map={ro}={OLD}/l2ro',
                    'ARCH=arm64','CROSS_COMPILE=aarch64-linux-gnu-','modules'],check=True)
            file=dst/'g0q_ml030.ko'
            sp.run(['file',file],check=True)
            print(name,digest(file))
            check('reproduction_'+name,digest(file),expected)


if __name__=='__main__':
    verify()
