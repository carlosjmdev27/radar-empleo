from fastapi import APIRouter

from app.api.errors import ok

router = APIRouter()


@router.get("/api/health")
def health() -> dict[str, object]:
    return ok({"status": "ok"})
