"""Verify actual composed CPU paths and OPP pairs without dumping device trees."""
from pathlib import Path
import re
import subprocess
import sys


def inspect(tree):
    script = subprocess.check_output(["dtc","-q","-q","-q","-I","dtb","-O","dts",tree],text=True)
    sets = []
    for policy, count, max_khz in [(0,17,1804800),(4,18,2419200),(7,20,2841600)]:
        table = script.split(f"\n\topp-table-cpu{policy} {{")[1].split("\n\t};")[0]
        rows = []
        for row in re.findall(r"\n\t\topp-[^\n]+ \{(.*?)\n\t\t\};",table,re.S):
            hi, lo = (int(n,0) for n in re.search("opp-hz = <([^>]+)>",row)[1].split())
            ddr,l3 = (int(n,0) for n in re.search("opp-peak-kBps = <([^>]+)>",row)[1].split())
            assert not hi and 0 < ddr <= 8368000 and 0 < l3 <= 51609600
            assert 'turbo-mode' not in row
            rows.append((lo//1000,ddr,l3))
        assert len(rows)==count and rows==sorted(rows) and rows[-1][0]==max_khz
        sets.append(rows)
    assert 'qcom,sm8250-epss-l3' in script
    assert 'qcom,sm8250-cpu-bwmon' in script and 'qcom,sm8250-llcc-bwmon' in script
    for i in range(8):
        cpu = script.split(f"\n\t\tcpu@{i * 0x100:x} {{")[1].split("\n\t\t};")[0]
        assert len(re.search("interconnects = <([^>]+)>",cpu)[1].split()) == 10
    return sets


if __name__=="__main__":
    assert __debug__
    base = Path(sys.argv[1])
    original = inspect(base/"candidate/board.dtb")
    for dt in sorted((base/"release-handoff").glob("board-*/output.dtb")):
        assert inspect(dt) == original
    print('OPP rows and peak pairs',[(len(rows),rows[-1]) for rows in original])
