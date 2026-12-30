"""Browser boundaries for apps serving a local workspace on one origin."""

from ipaddress import ip_address

from starlette.datastructures import MutableHeaders
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


def is_loopback(host: str | None) -> bool:
    if not host:
        return False
    if host.lower().rstrip(".") == "localhost":
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def on_device(connection: HTTPConnection) -> bool:
    """Require loopback at both ends, independently of the Host and Origin headers."""
    server = connection.scope.get("server")
    peer = connection.client
    return bool(server and is_loopback(server[0]) and peer and is_loopback(peer.host))


def _local_request(request: HTTPConnection) -> bool:
    server = request.scope.get("server")
    try:
        if server and is_loopback(server[0]) and not is_loopback(request.url.hostname):
            return False
        scheme = "https" if request.url.scheme in {"https", "wss"} else "http"
        origin = f"{scheme}://{request.url.netloc}"
    except ValueError:
        return False
    # Native clients need no browser headers. The web UI and API share an origin.
    if any(value != origin for value in request.headers.getlist("origin")):
        return False
    site = request.headers.get("sec-fetch-site")
    if site in {"same-site", "cross-site"}:
        return request.scope.get("method") == "GET" and request.url.path == "/"
    return True


class LocalBrowserPolicy:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return
        if not _local_request(HTTPConnection(scope)):
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
            else:
                response = JSONResponse({"detail": "Use the local app address."}, status_code=403)
                await response(scope, receive, send)
            return

        async def private_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                if not scope["path"].startswith("/static/"):
                    headers["Cache-Control"] = "no-store"
                headers["X-Frame-Options"] = "DENY"
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Referrer-Policy"] = "no-referrer"
                headers["Content-Security-Policy"] = "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
            await send(message)

        await self.app(scope, receive, private_headers)
