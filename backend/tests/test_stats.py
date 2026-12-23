from httpx import AsyncClient


async def test_stats_count_requests_per_route_path(client: AsyncClient) -> None:
    await client.get("/api/posts/1")
    await client.get("/api/posts/2")
    await client.get("/health")
    await client.get("/no-such-path")

    response = await client.get("/internal/stats")

    assert response.json() == {"requests": {"/api/posts/{post_id}": 2, "/health": 1}}
