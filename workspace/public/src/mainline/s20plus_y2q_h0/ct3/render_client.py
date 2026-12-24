"""Render only the local unprivileged operator client, never a guest credential."""
from pathlib import Path

def render(peer):
    src=Path(__file__).resolve().parent
    return (src/'client.py').read_text().replace('BOUND_HOST',str(peer)).replace(
        '# REQUEST_FUNCTIONS',(src/'requests.py').read_text())


def install(directory,peer):
    client=directory/'ct1-client'
    client.write_text(render(peer))
    client.chmod(0o700)
