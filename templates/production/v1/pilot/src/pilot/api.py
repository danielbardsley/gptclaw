"""Versioned JSON endpoints and a same-origin, token-free receipt link."""

import json
import secrets
import threading
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import UUID4, BaseModel, ConfigDict, Field

from .config import Settings
from .mail import Mail
from .migrate import ready
from .service import Conflict, Denied, Limit, Receipt, Requests, Submission

ASSETS = Path(__file__).parent
PAGE = (ASSETS / "index.html").read_text()
SCRIPT = (ASSETS / "app.js").read_text()
STYLE = (ASSETS / "app.css").read_text()


class Credentials(BaseModel):
    """A controlled identifier and privately issued high-entropy token."""

    model_config = ConfigDict(extra="forbid")
    account: str = Field(pattern=r"^[a-z][a-z0-9-]{0,31}$")
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43,128}$")


class Admission:
    """Single-process failsafe in addition to per-project ingress controls."""

    def __init__(self) -> None:
        """Bound aggregate requests without trusting forwarded client headers."""
        self.start = time.monotonic()
        self.count = 0
        self.lock = threading.Lock()

    def allow(self) -> bool:
        """Apply a short fixed window independent of health checks."""
        with self.lock:
            now = time.monotonic()
            if now - self.start >= 60:
                self.start, self.count = now, 0
            self.count += 1
            return self.count <= 120


def error(status: int) -> JSONResponse:
    """Omit echoed input, addresses, identifiers and implementation details."""
    return JSONResponse({"error": "Request unavailable"}, status_code=status)


def create_app(settings: Settings, mail: Mail) -> FastAPI:
    """Build the application with docs/debug routes disabled."""
    app = FastAPI(
        title="Request receipts",
        version="1",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
    )
    service = Requests(settings, mail)
    admission = Admission()
    local = settings.db.development
    cookie = "pilot" if local else "__Host-pilot"
    host = settings.origin.split("://", 1)[1]

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError) -> Response:
        """Avoid default inclusion of invalid credential fields."""
        return error(422)

    @app.middleware("http")
    async def boundary(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Check routing and CSRF policy before parsing credentials or text."""
        start = time.monotonic()
        status = 0
        if request.url.path not in {"/health", "/ready"}:
            if request.headers.get("host") != host:
                status = 404
            elif not admission.allow():
                status = 429
            elif request.method in {"POST", "DELETE"}:
                if request.headers.get("origin") != settings.origin:
                    status = 403
                elif request.method == "POST":
                    length = request.headers.get("content-length", "")
                    if (
                        not length.isascii()
                        or not length.isdigit()
                        or len(length) > 4
                        or int(length) > 2048
                    ):
                        status = 413
                    elif (
                        request.headers.get("content-type")
                        != "application/json"
                    ):
                        status = 415
        try:
            result = error(status) if status else await call_next(request)
        except Denied:
            result = error(401)
        except Conflict:
            result = error(409)
        except Limit:
            result = error(429)
        except Exception:
            result = error(503)
        result.headers.update(
            {
                "Cache-Control": "private, no-store",
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
            }
        )
        if not local:
            result.headers["Strict-Transport-Security"] = "max-age=31536000"
        print(
            json.dumps(
                {
                    "event": "http",
                    "id": secrets.token_hex(8),
                    "method": (
                        request.method
                        if request.method in {"GET", "POST", "DELETE"}
                        else "OTHER"
                    ),
                    "route": getattr(
                        request.scope.get("route"), "path", "unmatched"
                    ),
                    "status": result.status_code,
                    "ms": int((time.monotonic() - start) * 1000),
                }
            ),
            flush=True,
        )
        return result

    @app.get("/health", include_in_schema=False)
    def health() -> Response:
        """Liveness requires no secrets or dependencies."""
        return Response("ok")

    @app.get("/ready", include_in_schema=False)
    def readiness() -> Response:
        """Reject missing access or incomplete migrations."""
        with settings.db.connect() as db:
            if not ready(db):
                return error(503)
            headers = (
                {"X-Release-Digest": settings.release}
                if settings.release
                else {}
            )
            return Response("ok", headers=headers)

    @app.get("/", include_in_schema=False)
    @app.get("/requests/{key}", include_in_schema=False)
    def page() -> Response:
        """Serve the same sign-in page, never embed account data."""
        return HTMLResponse(PAGE)

    @app.get("/app.css", include_in_schema=False)
    def style() -> Response:
        """Serve scoped styles under the same origin."""
        return Response(STYLE, media_type="text/css")

    @app.get("/app.js", include_in_schema=False)
    def script() -> Response:
        """Return the reviewed client with no deployment-specific values."""
        return Response(SCRIPT, media_type="text/javascript")

    @app.post("/api/v1/session", status_code=204, operation_id="signIn")
    def login(body: Credentials) -> Response:
        """Issue a short-lived, HttpOnly same-origin session."""
        session = service.login(body.account, body.token)
        response = Response(status_code=204)
        response.set_cookie(
            cookie,
            session,
            secure=not local,
            httponly=True,
            samesite="strict",
            max_age=900,
        )
        return response

    @app.delete("/api/v1/session", status_code=204, operation_id="signOut")
    def logout(request: Request) -> Response:
        """Revoke the session and remove the cookie."""
        service.logout(request.cookies.get(cookie, ""))
        response = Response(status_code=204)
        response.delete_cookie(
            cookie, secure=not local, httponly=True, samesite="strict"
        )
        return response

    @app.post("/api/v1/requests", operation_id="saveRequest")
    def save(request: Request, item: Submission) -> Receipt:
        """Save once and return the status of the same receipt on retry."""
        return service.submit(
            service.who(request.cookies.get(cookie, "")), item
        )

    @app.get("/api/v1/requests/{key}", operation_id="readRequest")
    def read(request: Request, key: UUID4) -> Receipt:
        """Reopen an owned request using a new or existing session."""
        receipt = service.read(
            service.who(request.cookies.get(cookie, "")), key
        )
        if not receipt:
            raise HTTPException(404)
        return receipt

    return app
