"""Remove every suspend target except CPU1's local silver domain."""
import shutil
import subprocess as sp

def specialize(base,work,dt):
    loader=work/'power-loader'
    shutil.copytree(base/'loader',loader,dirs_exist_ok=True)
    p=loader/'compose.c'
    text=p.read_text()
    assert text.count('rdinit=/init cpuidle.off=1')==1
    p.write_text(text.replace('rdinit=/init cpuidle.off=1','rdinit=/init'))
    sp.run(['fdtput','-ts',dt,'/chosen','bootargs','rdinit=/init'],check=True)
    sp.run(['fdtput','-tu',dt,'/','samsung,server-seconds','1800'],check=True)
    for name in ('0','2','3','4','5','6','7','-cluster0'):
        sp.run(['fdtput','-d',dt,'/psci/power-domain-cpu'+name,'domain-idle-states'],check=True)
    return loader

IMAGES = {
    'board':'36353532ebe8215c521c680b4393c62607ab04dbdd8f481fb2fb01e874005253',
    'model':'3736bfc7287bd90b121b69e8f76c22b27192d43938891483e69d7b461a3343df',
}
