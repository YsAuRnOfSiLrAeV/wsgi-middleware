import re
from typing import Any, Callable, Dict, List, Optional, Pattern, Tuple

Handler = Callable[["Request"], Tuple[str, List[Tuple[str, str]], bytes]]
Middleware = Callable[[Handler], Handler]


class Request:
    def __init__(self, environ: Dict[str, Any]):
        self.environ = environ
        self.method = (environ.get("REQUEST_METHOD") or "GET").upper()
        self.path = environ.get("PATH_INFO") or "/"

        self.headers: Dict[str, str] = {}
        for k, v in environ.items():
            if isinstance(k, str) and k.startswith("HTTP_"):
                name = k[5:].replace("_", "-").title()
                self.headers[name] = v
        if "CONTENT_TYPE" in environ:
            self.headers["Content-Type"] = environ["CONTENT_TYPE"]
        if "CONTENT_LENGTH" in environ:
            self.headers["Content-Length"] = environ["CONTENT_LENGTH"]

    def header(self, name: str, default: Optional[str] = None) -> Optional[str]:
        return self.headers.get(name, default)


class MyAPI:
    def __init__(self):
        self._routes: List[Tuple[str, Pattern[str], Handler]] = []
        self.middlewares: List[Middleware] = []

    def add_middleware(self, middleware: Middleware) -> None:
        self.middlewares.append(middleware)

    def middleware(self):
        def deco(fn: Middleware) -> Middleware:
            self.add_middleware(fn)
            return fn
        return deco

    def add_route(self, method: str, pattern: str, handler: Handler) -> None:
        self._routes.append((method.upper(), self._compile_pattern(pattern), handler))

    def get(self, pattern: str):
        def deco(fn: Handler) -> Handler:
            self.add_route("GET", pattern, fn)
            return fn
        return deco

    def post(self, pattern: str):
        def deco(fn: Handler) -> Handler:
            self.add_route("POST", pattern, fn)
            return fn
        return deco

    def __call__(self, environ, start_response):
        req = Request(environ)
        allow: List[str] = []
        bad_request = False

        for m, rx, handler in self._routes:
            mo = rx.fullmatch(req.path)
            if not mo:
                continue
            if m != req.method:
                if m not in allow:
                    allow.append(m)
                continue

            final = handler
            for mw in reversed(self.middlewares):
                final = mw(final)

            try:
                status, headers, body = final(req)
            except Exception as e:
                body = f"Internal Server Error\n{e.__class__.__name__}".encode("utf-8")
                start_response("500 Internal Server Error", [
                    ("Content-Type", "text/plain; charset=utf-8"),
                    ("Content-Length", str(len(body))),
                ])
                return [body]

            if not any(h[0].lower() == "content-length" for h in headers):
                headers.append(("Content-Length", str(len(body))))
            if not any(h[0].lower() == "content-type" for h in headers):
                headers.append(("Content-Type", "text/plain; charset=utf-8"))

            start_response(status, headers)
            return [body]

        if allow:
            body = b"Method Not Allowed"
            start_response("405 Method Not Allowed", [
                ("Content-Type", "text/plain; charset=utf-8"),
                ("Content-Length", str(len(body))),
                ("Allow", ", ".join(sorted(set(allow)))),
            ])
            return [body]

        if bad_request:
            body = b"Bad Request"
            start_response("400 Bad Request", [
                ("Content-Type", "text/plain; charset=utf-8"),
                ("Content-Length", str(len(body))),
            ])
            return [body]

        body = b"Not Found"
        start_response("404 Not Found", [
            ("Content-Type", "text/plain; charset=utf-8"),
            ("Content-Length", str(len(body))),
        ])
        return [body]

    def _compile_pattern(self, pattern: str) -> Pattern[str]:
        def repl(m):
            name = m.group("name")
            return f"(?P<{name}>[^/]+)"

        rx = re.sub(
            r"<(?P<name>[a-zA-Z_][a-zA-Z0-9_]*)>",
            repl,
            pattern,
        )
        return re.compile(f"^{rx}$")