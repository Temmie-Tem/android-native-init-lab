import subprocess
import sys
from pathlib import Path
from stage import pack
from vm import check, run

if __name__ == "__main__":
    w = Path(sys.argv[1])
    check(w.resolve())
    data = subprocess.check_output(["tar", "--exclude=__pycache__", "-C",
                                    Path(__file__).parent / "deploy", "-czf", "-", "."])
    sys.exit(run(w, b"set -e\n" + pack(data, "port") +
                 b"mkdir -p /run/port; tar xzf /run/port.tgz -C /run/port; sh /run/port/setup.sh\n"))
