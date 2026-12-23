from conftest import World
from httpx import AsyncClient

from feed.services.sessions import sign_session


async def test_session_cookie_is_signed_and_can_be_dropped(
    client: AsyncClient, world: World
) -> None:
    signed_in = await client.post("/api/session", json={"user_id": world.reader_id})
    cookie = signed_in.headers["set-cookie"]
    signed_out = await client.delete("/api/session")
    write = await client.post(
        "/api/follows", json={"target_type": "author", "target_id": world.author_id}
    )

    assert cookie.startswith("session=")
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert signed_out.status_code == 204
    assert write.status_code == 401


async def test_unknown_user_gets_no_session(client: AsyncClient, world: World) -> None:
    response = await client.post("/api/session", json={"user_id": 999})

    assert response.status_code == 404
    assert "set-cookie" not in response.headers


async def test_unauthenticated_writes_are_refused(client: AsyncClient, world: World) -> None:
    forged = sign_session("another-secret-of-someone", world.reader_id)
    post = {"text": "x", "media_url": "https://a.test/x", "category_ids": [1]}
    follow = {"target_type": "author", "target_id": world.author_id}
    for headers in ({}, {"cookie": f"session={forged}"}, {"cookie": "session=garbage"}):
        responses = [
            await client.post("/api/posts", json=post, headers=headers),
            await client.delete("/api/posts/1", headers=headers),
            await client.post("/api/follows", json=follow, headers=headers),
            await client.post("/api/follows", data=follow, headers=headers),
            await client.delete(f"/api/follows/author/{world.author_id}", headers=headers),
        ]

        assert [response.status_code for response in responses] == [401] * 5
