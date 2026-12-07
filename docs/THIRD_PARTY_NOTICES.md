# Third-party notices

## T3 Code

Source: https://github.com/pingdotgg/t3code

Copyright (c) 2026 T3 Tools Inc. Licensed under the MIT License.

The schema-only fixtures (`tests/schema_fixture.sql` and `tests/schema_fixture_130.sql`) come from the T3 Code 0.1.9 and 0.1.14 database schemas. Imported thread/provider initialization, event shapes, projection updates, history-alignment compatibility and transcript deduplication behavior in `src/autosync.py` and `src/writer.cjs` were developed with reference to the corresponding T3 implementation. They are treated as containing adaptations of that work for attribution purposes.

The complete upstream permission notice is included in [licenses/T3-CODE-MIT.txt](../licenses/T3-CODE-MIT.txt). It must accompany redistributed copies or substantial portions of the referenced implementation, including release packages.

The optional live bridge (`src/live_runtime.py`, `src/live_server.mjs`) adapts the T3 0.1.14 AgentSessionImporter service to start a scoped worker using its EventSink and provider runtime repository. Setup creates a private modified copy from the user's installed T3 archive. The upstream MIT notice applies to those adaptations and the local copied server; the downloadable updater does not bundle the T3 runtime.

No T3 application binaries, real conversations, credentials or database contents are distributed by this project.

Python and Node.js are separately installed runtimes; their binaries are not included in the release archive.
