import json

import pytest

from src.eon.audit import AuditIntegrityError, AuditLog


def test_audit_log_persists_and_verifies_hash_chain(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    first = log.append(
        action="observation.created",
        resource_type="observation",
        resource_id="obs-001",
        actor="configured-bearer",
    )
    second = log.append(
        action="observation.deleted",
        resource_type="observation",
        resource_id="obs-001",
        actor="configured-bearer",
    )

    assert second["previous_hash"] == first["event_hash"]
    assert log.verify() == {
        "valid": True,
        "event_count": 2,
        "last_event_hash": second["event_hash"],
        "error": None,
    }
    reopened = AuditLog(tmp_path / "audit.jsonl")
    assert reopened.list_events(limit=10)[0]["action"] == "observation.deleted"


def test_audit_log_detects_tampering_and_refuses_append(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    log.append(
        action="observation.created",
        resource_type="observation",
        resource_id="obs-002",
        actor="local-development",
    )
    record = json.loads(path.read_text(encoding="utf-8"))
    record["resource_id"] = "obs-altered"
    path.write_text(json.dumps(record) + "\n", encoding="utf-8")

    verification = log.verify()
    assert verification["valid"] is False
    assert verification["error"] == "hash_mismatch_at_line_1"
    with pytest.raises(AuditIntegrityError):
        log.append(
            action="observation.deleted",
            resource_type="observation",
            resource_id="obs-002",
            actor="local-development",
        )


def test_audit_log_supports_empty_file_and_filters(tmp_path):
    log = AuditLog(tmp_path / "nested" / "audit.jsonl")
    assert log.verify()["valid"] is True
    log.append(
        action="observation.created",
        resource_type="observation",
        resource_id="obs-003",
        actor="local-development",
        details={"source": "csv"},
    )
    log.append(
        action="observation.deleted",
        resource_type="observation",
        resource_id="obs-003",
        actor="local-development",
    )

    assert len(log.list_events(action="observation.created")) == 1
    assert len(log.list_events(limit=1, offset=1)) == 1
