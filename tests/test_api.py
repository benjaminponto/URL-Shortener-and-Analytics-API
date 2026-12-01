from app.rate_limiter import TokenBucket, limiter


def test_create_redirect_and_stats(client):
    r = client.post("/api/urls", json={"target_url": "https://example.com/page"})
    assert r.status_code == 201
    code = r.json()["code"]

    for _ in range(3):
        resp = client.get(
            f"/{code}", follow_redirects=False, headers={"referer": "https://news.test"}
        )
        assert resp.status_code == 307
        assert resp.headers["location"] == "https://example.com/page"

    stats = client.get(f"/api/urls/{code}/stats").json()
    assert stats["total_clicks"] == 3
    assert stats["top_referrers"][0] == {"referrer": "https://news.test", "clicks": 3}
    assert sum(d["clicks"] for d in stats["clicks_by_day"]) == 3


def test_custom_code_conflict(client):
    body = {"target_url": "https://example.com", "custom_code": "mylink"}
    assert client.post("/api/urls", json=body).status_code == 201
    assert client.post("/api/urls", json=body).status_code == 409


def test_unknown_code_404(client):
    assert client.get("/nope123", follow_redirects=False).status_code == 404


def test_invalid_url_rejected(client):
    assert client.post("/api/urls", json={"target_url": "not-a-url"}).status_code == 422


def test_token_bucket_refills():
    b = TokenBucket(capacity=2, refill_per_sec=1.0)
    assert b.consume(now=b.last)[0]
    assert b.consume(now=b.last)[0]
    assert not b.consume(now=b.last)[0]
    assert b.consume(now=b.last + 1.0)[0]


def test_api_returns_429_when_limit_exceeded(client):
    limiter.capacity, limiter.refill_per_sec = 3, 0.001
    limiter.reset()
    try:
        codes = [client.get("/health").status_code for _ in range(5)]
        assert codes[:3] == [200, 200, 200]
        assert codes[3] == 429
        assert "Retry-After" in client.get("/health").headers
    finally:
        limiter.capacity, limiter.refill_per_sec = 20, 1.0
        limiter.reset()


def test_homepage_and_list(client):
    assert client.get("/").status_code == 200
    client.post("/api/urls", json={"target_url": "https://example.com/a", "custom_code": "aaa"})
    client.get("/aaa", follow_redirects=False)
    rows = client.get("/api/urls").json()
    assert rows[0]["code"] == "aaa" and rows[0]["total_clicks"] == 1
