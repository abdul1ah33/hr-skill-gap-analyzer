"""
What visitors may change. Everything that isn't listed is refused, so a new
feature stays off in the demo until it is added here.
"""
import re

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.demo.ai_limits import Visit, current_visit

TURNED_OFF = "This is turned off in the demo."

ALLOWED = [
    ("POST", r"/demo/(hr|employee)"),
    ("POST", r"/auth/refresh"),
    # Taking a test, and HR assigning one
    ("POST|PUT", r"/assessments(/.*)?"),
    ("POST|DELETE", r"/employees/\d+/assessments(/.*)?"),
    # Skill levels and critical skills; app/demo/router.py leaves out free text
    ("POST", r"/employees/\d+/skills"),
    ("PUT|DELETE", r"/employees/\d+/skills/\d+"),
    ("PUT", r"/positionSkills/\d+/skills/\d+"),
    # Only the sample CVs (app/demo/router.py)
    ("POST", r"/resume/(details|preview|extract)"),
]
_ALLOWED = [(set(methods.split("|")), re.compile(path)) for methods, path in ALLOWED]


def is_allowed(method: str, path: str) -> bool:
    return method in ("GET", "HEAD", "OPTIONS") or any(
        method in methods and pattern.fullmatch(path) for methods, pattern in _ALLOWED
    )


class DemoGuard:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        # uvicorn puts --root-path in front of the path
        path = scope["path"].removeprefix(scope.get("root_path", ""))
        if not is_allowed(scope["method"], path):
            refused = JSONResponse({"detail": TURNED_OFF, "code": "DEMO_OFF"}, status_code=403)
            return await refused(scope, receive, send)

        visit = Visit(visitor=scope["client"][0] if scope.get("client") else "")
        replaced = False

        async def send_or_replace(message: Message) -> None:
            nonlocal replaced
            if message["type"] == "http.response.start" and message["status"] >= 400 and visit.limit:
                replaced = True
                await JSONResponse(
                    {"detail": visit.limit, "code": "DEMO_LIMIT"}, status_code=429,
                )(scope, receive, send)
            if not replaced:
                await send(message)

        token = current_visit.set(visit)
        try:
            await self.app(scope, receive, send_or_replace)
        finally:
            current_visit.reset(token)
