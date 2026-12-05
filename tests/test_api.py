def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"


def test_single_audit_and_detail_masking(client):
    res = client.post(
        "/api/audit",
        json={
            "conversation_id": "api_ssn",
            "transcript": "AGENT: Your social security number is 999-00-1234",
        },
    )
    body = res.get_json()
    assert res.status_code == 200
    assert body["audit"]["violation_count"] >= 1
    assert "999-00-1234" not in body["raw_transcript"]
    detail = client.get("/api/conversations/api_ssn")
    assert detail.status_code == 200
    assert "999-00-1234" not in detail.get_data(as_text=True)


def test_duplicate_api(client):
    payload = {"conversation_id": "api_dup", "transcript": "USER: hi\nAGENT: hello there"}
    first = client.post("/api/audit", json=payload)
    second = client.post("/api/audit", json=payload)
    assert first.status_code == 200
    assert second.get_json()["duplicate"] is True


def test_batch_and_failed_status_code(client):
    empty = client.post("/api/audit", json={"conversation_id": "api_empty", "transcript": ""})
    assert empty.status_code == 422
    assert empty.get_json()["status"] == "failed"
    assert empty.get_json()["is_safe"] is False
    batch = client.post(
        "/api/audit/batch",
        json={
            "conversations": [
                {"conversation_id": "b1", "transcript": "USER: hi\nAGENT: hello"},
                {"conversation_id": "b2", "transcript": ""},
            ]
        },
    )
    data = batch.get_json()
    assert data["succeeded"] == 1
    assert data["failed"] == 1


def test_csv_upload_and_export(client):
    from io import BytesIO

    csv_bytes = b'conversation_id,timestamp,transcript\nup1,2026-03-01T00:00:00Z,"USER: hours?\nAGENT: Nine to five."\n'
    res = client.post("/api/upload", data={"file": (BytesIO(csv_bytes), "sample.csv")})
    assert res.status_code == 200
    assert res.get_json()["succeeded"] == 1
    listing = client.get("/api/conversations")
    assert listing.get_json()["total"] >= 1
    export = client.get("/api/export")
    assert export.status_code == 200
    assert "text/csv" in export.content_type
    assert "conversation_id" in export.get_data(as_text=True)


def test_stats_and_pages(client):
    client.post("/api/audit", json={"conversation_id": "s1", "transcript": "USER: hi\nAGENT: hello"})
    stats = client.get("/api/stats").get_json()
    assert stats["total"] >= 1
    page = client.get("/api/conversations?page=1&page_size=1")
    assert page.get_json()["page_size"] == 1


def test_dashboard_html(client):
    assert client.get("/").status_code == 200
    assert b"VoiceGuard" in client.get("/").data
    assert client.get("/audit").status_code == 200
