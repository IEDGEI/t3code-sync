# Reporting a security issue

For a vulnerability, use GitHub's private vulnerability reporting when it is enabled. If unavailable, open an issue containing only a request for a private reporting channel; do not include exploit details or private conversation data.

Do not upload T3 or Codex databases, credentials, transcripts, backup files, or unredacted logs. Status reports can include conversation titles, identifiers and personal file paths.

The `source-cache` directory contains compressed selected conversation text and parser cursors. It is private, disposable local state; never attach it to a report or commit it. Cache/prefix checksums detect accidental damage and changed source history, not attacks by another process with control of the same user's files.

The project writes T3's local database. Supported-schema checks, stopped-app guards, verified backups and atomic transactions are part of the security boundary and must not be bypassed to enable an unsupported version.

Optional Windows live mode uses a separate pinned server copy and T3's in-process EventSink, transaction, thread locks and publication path. It does not disable the offline writer's stopped-app guard. Remote clients use T3's authenticated pairing/Connect flows; the updater does not open a public or unauthenticated listener. Treat the live configuration, server copy and local backups as private user-owned state.
