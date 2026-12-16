"""Fixed loopback VM regression. Only aggregate frequencies from 9,409 May archive rows."""
from concurrent.futures import ThreadPoolExecutor
import http.client
import json
from pathlib import Path
import random
import socket
import sys
import time

from vm import check

ENDPOINT = ("127.0.0.1", 18080)
METHODS = {"GET": 5240, "PUT": 3592, "HEAD": 224, "POST": 215, "OPTIONS": 18 + 120}
PATHS = {"/observation": 5837, "/": 1793, "/.well-known/example": 463, "/favicon.ico": 304,
         "/php": 253, "/vendor": 210, "/api": 136, "/admin": 114, "/index": 106,
         "/login": 74, "/robots.txt": 73, "/wp": 26, "/cgi": 20}
AGENTS = {"Mozilla/5.0 (VM)": 7236, "Synthetic/1": 1624, "": 237,
          "Go-http-client/1.1": 137, "Python/3": 103, "curl/8": 71, "TestBot": 1}
PHASES = (("A", 1800, 965), ("B", 1800, 9650), ("C", 300, 1200))


def draw(rng, dist):
    return rng.choices(list(dist), weights=list(dist.values()))[0]


def request(phase, seq, kind, method, path, agent, due):
    start = time.monotonic()
    result = {"phase": phase, "n": seq, "kind": kind, "t": time.time(), "late": start - due}
    try:
        if kind == "partial":
            with socket.create_connection(ENDPOINT, timeout=8) as s:
                s.sendall(b"GET / HTTP/1.1\r\nHost: vm.invalid\r\nX-Partial: ")
                time.sleep(1)
                s.sendall(b"x")
                reply = s.recv(100)
                result["status"] = int(reply.split()[1]) if reply else "closed"
        else:
            conn = http.client.HTTPConnection(*ENDPOINT, timeout=8)
            try:
                body = b"x" * 20000 if kind == "large" else (
                    b"synthetic" if method in ("PUT", "POST") else None)
                conn.request(method, path, body, {"User-Agent": agent, "Host": "vm.invalid"})
                response = conn.getresponse()
                result.update(status=response.status, size=len(response.read()))
            finally:
                conn.close()
    except (OSError, http.client.HTTPException) as e:
        result["status"] = type(e).__name__
    result["ms"] = (time.monotonic() - start) * 1000
    return result


def phase_run(out, phase, seconds, count):
    rng = random.Random(20261217)
    begin = time.monotonic()
    batch = 8 if phase == "C" else 1
    pending = []
    print(phase, "begin", time.time(), flush=True)
    with ThreadPoolExecutor(max_workers=16) as pool:
        for n in range(0, count, batch):
            due = begin + n * seconds / count
            time.sleep(max(0, due - time.monotonic()))
            for j in range(batch):
                kind = ("normal" if batch == 1 else "partial" if j == 0 else
                        "large" if j < 3 else "parallel")
                method = "POST" if kind == "large" else draw(rng, METHODS)
                pending.append(pool.submit(request, phase, n + j, kind, method,
                                           draw(rng, PATHS), draw(rng, AGENTS), due))
            for job in pending[:]:
                if job.done():
                    print(json.dumps(job.result()), file=out, flush=True)
                    pending.remove(job)
        for job in pending:
            print(json.dumps(job.result()), file=out, flush=True)
    time.sleep(max(0, begin + seconds - time.monotonic()))
    print(phase, "end", time.time(), flush=True)


if __name__ == "__main__":
    w = Path(sys.argv[1])
    check(w.resolve())
    with (w / "load.jsonl").open("x") as out:
        for args in PHASES:
            phase_run(out, *args)
