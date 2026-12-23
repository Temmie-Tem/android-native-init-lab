"""Repeat the retained 4 MiB check on base2 using an isolated local GDB socket."""
import runpy
from build2 import BASE, b, local_adapter, read

original = b.local_adapter

def capacity_adapter(path, pin, changes, bindings):
    if path.name == "handoff.py":
        changes = changes + [("sock='handoff.sock'", "sock='limit.sock'")]
    return original(path, pin, changes, bindings)

if __name__ == "__main__":
    b.local_adapter = capacity_adapter
    read(BASE/"capacity.py", "e3c4a9d4217748a6aab64da728f2759c7c06bf168792f370d5f40f82caedd384")
    runpy.run_path(str(BASE/"capacity.py"), run_name="__main__")
