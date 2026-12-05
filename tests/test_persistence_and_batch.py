from src.services.audit_engine import AuditEngine
from src.services.invariant_validator import failed_result
from src.services.masking import mask_value


def test_persistence_roundtrip(engine, repo):
    result = engine.analyze("USER: hours?\nAGENT: 8 to 8.", conversation_id="persist_1")
    saved = repo.save_result(result)
    loaded = repo.get_conversation("persist_1", masked=True)
    assert loaded["conversation_id"] == "persist_1"
    assert loaded["audit"]["risk_score"] == saved["audit"]["risk_score"]
    assert loaded["status"] == "audited"


def test_duplicate_conversation_id_does_not_insert_second_row(engine, repo, conn):
    first = engine.analyze("USER: hi\nAGENT: hello", conversation_id="dup_id")
    repo.save_result(first)
    second = engine.analyze("USER: hi\nAGENT: hello", conversation_id="dup_id")
    again = repo.save_result(second)
    assert again["duplicate"] is True
    count = conn.execute("SELECT COUNT(*) AS n FROM conversations").fetchone()["n"]
    assert count == 1


def test_duplicate_content_hash_reuses_audit(engine, repo, conn):
    repo.save_result(engine.analyze("USER: same text\nAGENT: same reply", conversation_id="hash_a"))
    again = repo.save_result(engine.analyze("USER: same text\nAGENT: same reply", conversation_id="hash_b"))
    assert again["duplicate"] is True
    assert again["duplicate_of"] == "hash_a"
    count = conn.execute("SELECT COUNT(*) AS n FROM conversations").fetchone()["n"]
    assert count == 1


def test_failed_processing_not_listed_as_safe(engine, repo):
    result = engine.analyze("   ", conversation_id="fail_1")
    saved = repo.save_result(result)
    assert saved["status"] == "failed"
    assert saved["is_safe"] is False
    assert saved["audit"]["risk_category"] == "PROCESSING_FAILED"
    listing = repo.list_conversations(flagged="false")
    ids = [i["conversation_id"] for i in listing["items"]]
    assert "fail_1" not in ids


def test_batch_keeps_successes_when_peer_fails(batch, conn):
    summary = batch.process_items(
        [
            {"conversation_id": "ok_1", "transcript": "USER: hours?\nAGENT: Nine to five."},
            {"conversation_id": "bad_1", "transcript": ""},
            {"conversation_id": "ok_2", "transcript": "USER: thanks\nAGENT: You are welcome."},
        ]
    )
    assert summary["succeeded"] == 2
    assert summary["failed"] == 1
    ids = {r["conversation_id"] for r in summary["results"]}
    assert {"ok_1", "ok_2", "bad_1"} <= ids
    stored = conn.execute("SELECT conversation_id, status FROM conversations").fetchall()
    by_id = {r["conversation_id"]: r["status"] for r in stored}
    assert by_id["ok_1"] == "audited"
    assert by_id["ok_2"] == "audited"
    assert by_id["bad_1"] == "failed"


def test_csv_batch(batch):
    csv_data = (
        "conversation_id,timestamp,transcript\n"
        "csv_1,2026-02-01T00:00:00Z,\"USER: hi\\nAGENT: hello\"\n"
        "csv_2,2026-02-01T01:00:00Z,\"USER: My SSN is 999-00-1234\\nAGENT: Recorded 999-00-1234\"\n"
    )
    summary = batch.process_csv(csv_data)
    assert summary["processed"] == 2
    assert summary["succeeded"] == 2


def test_masking_hides_ssn_and_email():
    text = "SSN 999-00-1234 email  casey.demo@example.net password is hunter2"
    masked = mask_value(text)
    assert "999-00-1234" not in masked
    assert "casey.demo@example.net" not in masked
    assert "hunter2" not in masked.lower() or "[REDACTED]" in masked


def test_dashboard_export_is_masked(engine, repo):
    repo.save_result(
        engine.analyze(
            "AGENT: Your social security number is 999-00-1234",
            conversation_id="mask_export",
        )
    )
    rows = repo.export_rows()
    blob = rows[0]["transcript_masked"]
    assert "999-00-1234" not in blob


def test_explicit_failure_persist(repo, conn):
    repo.save_result(failed_result("boom_1", "2026-01-01T00:00:00Z", "disk full"))
    row = conn.execute("SELECT status FROM audits WHERE conversation_id='boom_1'").fetchone()
    assert row["status"] == "failed"
