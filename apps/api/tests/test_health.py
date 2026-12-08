from httpx import ASGITransport, AsyncClient

from app.main import app


async def test_health_liveness():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health/live")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["service"] == "brandkotha-api"


async def test_root_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "BrandKotha"
        assert data["status"] == "healthy"


async def test_readiness_ok_when_database_and_redis_are_up(client):
    response = await client.get("/api/v1/health/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert data["database"] == "ok"
    assert data["cache"] == "ok"


async def test_readiness_returns_503_when_redis_is_unreachable(client, monkeypatch):
    from app.core import config

    monkeypatch.setattr(config.settings, "REDIS_URL", "redis://localhost:1/0")
    response = await client.get("/api/v1/health/ready")
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "degraded"
    assert data["cache"] == "unreachable"
    assert data["database"] == "ok"
