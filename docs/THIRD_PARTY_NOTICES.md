# Third-party notices

## T3 Code

Source: https://github.com/pingdotgg/t3code

Copyright (c) 2026 T3 Tools Inc. Licensed under the MIT License.

The schema-only fixtures (`tests/schema_fixture.sql` and `tests/schema_fixture_130.sql`) come from the T3 Code 0.1.9 and 0.1.14 database schemas. Imported thread/provider initialization, event shapes, projection updates, history-alignment compatibility and transcript deduplication behavior in `src/autosync.py` and `src/writer.cjs` were developed with reference to the corresponding T3 implementation. They are treated as containing adaptations of that work for attribution purposes.

The complete upstream permission notice is included in [licenses/T3-CODE-MIT.txt](../licenses/T3-CODE-MIT.txt). It must accompany redistributed copies or substantial portions of the referenced implementation, including release packages.

No T3 application binaries, real conversations, credentials or database contents are distributed by this project.

Python and Node.js are separately installed runtimes; their binaries are not included in the release archive.
