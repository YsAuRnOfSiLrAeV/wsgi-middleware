from wsgiref.simple_server import make_server
from typing import List, Tuple
import time

from myapi import MyAPI, Request, Handler

app = MyAPI()

@app.middleware()
def logging_middleware(next_handler: Handler) -> Handler:
    def wrapped(req: Request):
        print(f"[LOG] -> {req.method} {req.path}")
        status, headers, body = next_handler(req)
        print(f"[LOG] <- {status} {req.path}")
        return status, headers, body
    return wrapped

@app.middleware()
def timing_middleware(next_handler: Handler) -> Handler:
    def wrapped(req: Request):
        t0 = time.perf_counter()
        status, headers, body = next_handler(req)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        headers = list(headers)
        headers.append(("X-Process-Time", f"{dt_ms:.2f}ms"))
        return status, headers, body
    return wrapped

@app.middleware()
def authorization_middleware(next_handler: Handler) -> Handler:
    def wrapped(req: Request):
        if req.path == "/secure":
            auth = req.header("Authorization")
            if not auth or not auth.startswith("Token "):
                body = b"Unauthorized"
                return ("401 Unauthorized",
                        [("Content-Type", "text/plain; charset=utf-8"),
                         ("Content-Length", str(len(body)))],
                        body)
            token = auth.split(" ", 1)[1].strip()
            if token != "ADMIN!!":
                body = b"Unauthorized"
                return ("401 Unauthorized",
                        [("Content-Type", "text/plain; charset=utf-8"),
                         ("Content-Length", str(len(body)))],
                        body)
        return next_handler(req)
    return wrapped

@app.middleware()
def footer_middleware(next_handler: Handler) -> Handler:
    def wrapped(req: Request):
        status, headers, body = next_handler(req)
        ctype = ""
        for k, v in headers:
            if k.lower() == "content-type":
                ctype = v.lower()
                break
        if "text/plain" in ctype or "text/html" in ctype or ctype == "":
            suffix = b"\n<!-- served by MyAPI -->"
            body = body + suffix
            new_headers: List[Tuple[str, str]] = []
            for k, v in headers:
                if k.lower() == "content-length":
                    continue
                new_headers.append((k, v))
            new_headers.append(("Content-Length", str(len(body))))
            headers = new_headers
        return status, headers, body
    return wrapped

@app.get("/log-test")
def log_test(req: Request):
    body = b"logging ok"
    return ("200 OK",
            [("Content-Type", "text/plain; charset=utf-8"),
             ("Content-Length", str(len(body)))],
            body)

@app.get("/time-test")
def time_test(req: Request):
    time.sleep(0.05)
    body = b"timing ok"
    return ("200 OK",
            [("Content-Type", "text/plain; charset=utf-8"),
             ("Content-Length", str(len(body)))],
            body)

@app.get("/secure")
def secure(req: Request):
    body = b"top secret content))"
    return ("200 OK",
            [("Content-Type", "text/plain; charset=utf-8"),
             ("Content-Length", str(len(body)))],
            body)

@app.get("/footer-test")
def footer_test(req: Request):
    html = b"<h1>Footer</h1><p>TEXT</p>"
    return ("200 OK",
            [("Content-Type", "text/html; charset=utf-8"),
             ("Content-Length", str(len(html)))],
            html)

with make_server("", 8010, app) as server:
    print("Serving on http://127.0.0.1:8000")
    server.serve_forever()