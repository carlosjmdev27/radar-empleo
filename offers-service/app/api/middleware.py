"""Middlewares ASGI: cabeceras seguras y límite de tamaño de la petición."""

import json

from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.hosts import is_local_host

BASE_SECURITY_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
}
CSP_VALUE = "default-src 'none'; frame-ancestors 'none'"
# Para respuestas creadas fuera de los middlewares (errores 500).
ALL_SECURITY_HEADERS = {**BASE_SECURITY_HEADERS, "content-security-policy": CSP_VALUE}
SECURITY_HEADERS = [(k.encode(), v.encode()) for k, v in BASE_SECURITY_HEADERS.items()]
CSP_HEADER = (b"content-security-policy", CSP_VALUE.encode())
TOO_LARGE_MESSAGE = "La petición es demasiado grande"
INVALID_HOST_MESSAGE = "Este servicio solo acepta peticiones dirigidas a esta máquina"
# La documentación interactiva carga scripts externos: no lleva CSP.
CSP_EXEMPT_PATHS = {"/docs", "/openapi.json"}


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = list(SECURITY_HEADERS)
        if scope["path"] not in CSP_EXEMPT_PATHS:
            headers.append(CSP_HEADER)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = list(message.get("headers", [])) + headers
            await send(message)

        await self.app(scope, receive, send_with_headers)


class LocalHostOnlyMiddleware:
    """Rechaza peticiones cuyo Host no es local: frena el DNS rebinding (una web externa que
    resuelve su dominio a 127.0.0.1 para que el navegador hable con este servicio)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        host = dict(scope["headers"]).get(b"host", b"").decode("latin-1")
        if is_local_host(host):
            await self.app(scope, receive, send)
            return
        body = json.dumps(
            {"success": False, "error": {"code": "INVALID_HOST", "message": INVALID_HOST_MESSAGE}}
        ).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 400,
                "headers": [(b"content-type", b"application/json"), *SECURITY_HEADERS, CSP_HEADER],
            }
        )
        await send({"type": "http.response.body", "body": body})


class PayloadTooLargeError(HTTPException):
    """Es una HTTPException para que FastAPI no la convierta en 400 al leer el cuerpo."""

    def __init__(self) -> None:
        super().__init__(status_code=413, detail=TOO_LARGE_MESSAGE)


class BodySizeLimitMiddleware:
    """Rechaza con 413 los cuerpos mayores que max_bytes, lleven o no Content-Length."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if self._declared_length(scope) > self.max_bytes:
            await self._reject(send)
            return

        received = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise PayloadTooLargeError
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except PayloadTooLargeError:
            if not response_started:
                await self._reject(send)

    @staticmethod
    def _declared_length(scope: Scope) -> int:
        for name, value in scope["headers"]:
            if name == b"content-length":
                try:
                    return int(value)
                except ValueError:
                    return 0
        return 0

    @staticmethod
    async def _reject(send: Send) -> None:
        body = json.dumps(
            {
                "success": False,
                "error": {
                    "code": "PAYLOAD_TOO_LARGE",
                    "message": TOO_LARGE_MESSAGE,
                },
            }
        ).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": body})
