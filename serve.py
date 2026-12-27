#!/usr/bin/env python3
"""
Self-contained static dev server with auto-reload for the portfolio site.
- Serves /home/user/uploads (the project root: index.html, style.css, images).
- Injects a tiny polling snippet into HTML so the browser reloads automatically
  whenever any file in the project changes (no external dependencies needed).
"""
import http.server
import socketserver
import os
import mimetypes
from urllib.parse import unquote, urlparse

ROOT = "/home/user/portfolio"
PORT = 8000
HOST = "0.0.0.0"

# 1s polling auto-reload (proxy-safe, works through the preview iframe).
RELOAD_SNIPPET = (
    '<script>(function(){var last=0;'
    'function check(){var x=new XMLHttpRequest();'
    'x.open("GET","/__livereload?"+Date.now(),true);'
    'x.onload=function(){var t=parseInt(x.responseText,10);'
    'if(t&&last&&t!==last){location.reload();}else if(t){last=t;}};'
    'x.send();}'
    'setInterval(check,1000);check();})();</script>'
)


def max_mtime():
    m = 0
    for dp, _, fns in os.walk(ROOT):
        for f in fns:
            try:
                m = max(m, os.path.getmtime(os.path.join(dp, f)))
            except OSError:
                pass
    return int(m)


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        # Auto-reload probe: returns the newest file mtime in the project.
        if parsed.path == "/__livereload":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(str(max_mtime()).encode())
            return

        path = unquote(parsed.path)
        if path == "/":
            path = "/index.html"
        fp = os.path.normpath(os.path.join(ROOT, path.lstrip("/")))
        if not fp.startswith(ROOT) or not os.path.isfile(fp):
            self.send_error(404)
            return

        with open(fp, "rb") as fh:
            data = fh.read()
        ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"

        # Inject auto-reload only into HTML responses.
        if ctype == "text/html" and b"</body>" in data:
            data = data.replace(b"</body>", RELOAD_SNIPPET.encode() + b"</body>", 1)

        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


if __name__ == "__main__":
    httpd = Server((HOST, PORT), Handler)
    print(f"Live server running at http://{HOST}:{PORT} serving {ROOT}")
    httpd.serve_forever()
