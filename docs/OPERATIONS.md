# EON operations guide

This guide covers audit review, integrity checks, backup and recovery boundaries for the current single-node deployment.

## Audit log location and lifecycle

The application writes `audit.jsonl` beside the file configured by `EON_DATA_PATH`. With the default configuration, the file is `.data/audit.jsonl`; in Docker Compose it is stored in the same persistent volume as `observations.json`.

The application records successful observation creation, import batches and deletion. Import events contain counts for received, created and duplicate rows. The log does not store bearer-token values or full observation request bodies.

Each line is a JSON event containing a unique ID, UTC timestamp, action, resource type and identifier, actor category, minimal operation details, previous hash and event hash. The first event uses a 64-character zero genesis hash. Every later event references the prior event hash. The writer flushes and calls `fsync` after appending.

## Verify audit integrity

When a bearer token is configured, send it to both audit endpoints.

PowerShell:

```powershell
$headers = @{ Authorization = "Bearer $env:EON_API_TOKEN" }
Invoke-RestMethod -Headers $headers http://127.0.0.1:8000/api/v1/audit/verify
Invoke-RestMethod -Headers $headers "http://127.0.0.1:8000/api/v1/audit/events?limit=100&offset=0"
```

Filter a specific event type:

```powershell
Invoke-RestMethod -Headers $headers "http://127.0.0.1:8000/api/v1/audit/events?action=observation.deleted&limit=100"
```

The verify response includes a Boolean `valid`, the verified event count, the last verified hash and an error code. Keep a copy of the original file if verification fails. Do not edit, truncate or reformat the source log during investigation.

## Interpreting write failures

Before each create, import or delete operation, EON verifies the existing audit chain. If the chain is already corrupted or the file is unreadable, the operation is rejected with HTTP 503 before the observation store is changed. The event is appended only after the observation write succeeds. The JSON observation store and JSONL audit log still do not share a transaction: an I/O failure occurring after the preflight check but during the audit append can return HTTP 503 after the observation itself has persisted. The response warns that the write may already exist.

Before retrying a request that returned HTTP 503, check whether the observation ID is already present, call the audit verify endpoint, preserve the original audit and observation files, and reconcile the event history. If verification reports corruption, event listing and further mutations are rejected; the verify endpoint remains available to report the failure.

## Backup and restore

Back up the observation file and the audit log as one consistent set. For the current single-node deployment, stop the service before copying the data directory, or use a filesystem/volume snapshot that captures both files consistently.

For Docker Compose, preserve the entire `eon-data` volume. Restore the observation file and matching audit log together. Restoring only one file can make operational history incomplete even when the application can still start.

Do not rotate or truncate the audit file manually: the current chain starts at a fixed genesis hash and does not yet support signed archival checkpoints. Long-term retention and verified archive anchoring are future milestones.

## Integrity model and limitations

The hash chain detects changed event content, missing lines, reordered events and malformed JSON when verified. It is not a digital signature, trusted timestamp, remote append-only service or write-once medium. A privileged administrator who can replace the complete file can rebuild its hashes.

The lock protects concurrent access within one application process only. Run one application worker with the current JSON/JSONL storage adapters. Multi-process or multi-node deployments require transactional shared storage and a stronger audit persistence design.

The actor field identifies only the authentication mode. The current shared bearer-token model does not identify individual human users. Do not interpret `configured-bearer` as a named user identity.

## Operational checklist

- Keep `.env` and bearer tokens out of version control.
- Expose production only behind HTTPS/TLS and network access controls.
- Restrict access to the persistent data volume.
- Verify audit integrity after restoration and before accepting further writes.
- Back up observations and audit history together.
- Define a retention and archival policy before sustained high-volume ingestion.
