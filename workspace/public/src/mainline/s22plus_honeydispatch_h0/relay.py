"""Loopback only. Mutually exclusive APT and inert fixture modes."""
import argparse
import http.server
import re
import shutil
import urllib.error
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.server.mode == "test":
            if self.path != "/fixture.txt":
                return self.send_error(404)
            data = b"HoneyDispatch inert VM test fixture\n"
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if not re.fullmatch(r"/debian/(?:dists/trixie/|pool/main/)[a-zA-Z0-9_.+~%/-]+", self.path):
            return self.send_error(403)
        opener = urllib.request.build_opener(NoRedirect)
        try:
            with opener.open("https://deb.debian.org" + self.path, timeout=90) as src:
                self.send_response(200)
                if src.headers.get("Content-Length"):
                    self.send_header("Content-Length", src.headers["Content-Length"])
                self.end_headers()
                shutil.copyfileobj(src, self.wfile)
        except urllib.error.HTTPError as exc:
            self.send_error(exc.code)
        except OSError as exc:
            self.log_error("%s", exc)
            self.send_error(502)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["install", "test"])
    mode = p.parse_args().mode
    with http.server.ThreadingHTTPServer(("127.0.0.1", 18081 if mode == "install" else 18082), Handler) as server:
        server.mode = mode
        server.serve_forever()
