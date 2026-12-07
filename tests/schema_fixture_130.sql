-- Schema only, from official T3 Code v0.1.14. See licenses/T3-CODE-MIT.txt.
CREATE TABLE "effect_sql_migrations" (
  migration_id integer PRIMARY KEY NOT NULL,
  created_at datetime NOT NULL DEFAULT current_timestamp,
  name VARCHAR(255) NOT NULL
);
CREATE TABLE orchestration_events (
      sequence INTEGER PRIMARY KEY AUTOINCREMENT,
      event_id TEXT NOT NULL UNIQUE,
      aggregate_kind TEXT NOT NULL,
      stream_id TEXT NOT NULL,
      stream_version INTEGER NOT NULL,
      event_type TEXT NOT NULL,
      occurred_at TEXT NOT NULL,
      command_id TEXT,
      causation_event_id TEXT,
      correlation_id TEXT,
      actor_kind TEXT NOT NULL,
      payload_json TEXT NOT NULL,
      metadata_json TEXT NOT NULL
    , application_event_version INTEGER NOT NULL DEFAULT 1);
CREATE VIRTUAL TABLE orchestration_v2_message_search USING fts5(
      text,
      content = '',
      contentless_delete = 1,
      tokenize = 'trigram remove_diacritics 1'
    );
CREATE TABLE orchestration_v2_projection_messages (
      message_id TEXT PRIMARY KEY,
      thread_id TEXT NOT NULL,
      run_id TEXT,
      node_id TEXT,
      role TEXT NOT NULL,
      streaming INTEGER NOT NULL,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      payload_json TEXT NOT NULL
    , search_text TEXT);
CREATE TABLE orchestration_v2_projection_metadata (
      projection_name TEXT PRIMARY KEY,
      schema_version INTEGER NOT NULL,
      last_sequence INTEGER NOT NULL,
      updated_at TEXT NOT NULL
    );
CREATE TABLE orchestration_v2_projection_provider_threads (
      provider_thread_id TEXT PRIMARY KEY,
      thread_id TEXT,
      owner_node_id TEXT,
      provider TEXT NOT NULL,
      provider_session_id TEXT,
      status TEXT NOT NULL,
      first_run_ordinal INTEGER,
      last_run_ordinal INTEGER,
      updated_at TEXT NOT NULL,
      payload_json TEXT NOT NULL
    , driver TEXT, provider_instance_id TEXT);
CREATE TABLE orchestration_v2_projection_runs (
      run_id TEXT PRIMARY KEY,
      thread_id TEXT NOT NULL,
      ordinal INTEGER NOT NULL,
      provider TEXT NOT NULL,
      provider_thread_id TEXT,
      status TEXT NOT NULL,
      requested_at TEXT NOT NULL,
      completed_at TEXT,
      payload_json TEXT NOT NULL
    , provider_instance_id TEXT);
CREATE TABLE orchestration_v2_projection_thread_item_counts (
      thread_id TEXT PRIMARY KEY,
      item_count INTEGER NOT NULL
    ) WITHOUT ROWID
  ;
CREATE TABLE orchestration_v2_projection_threads (
      thread_id TEXT PRIMARY KEY,
      project_id TEXT NOT NULL,
      title TEXT NOT NULL,
      default_provider TEXT NOT NULL,
      runtime_mode TEXT NOT NULL,
      interaction_mode TEXT NOT NULL,
      active_provider_thread_id TEXT,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      archived_at TEXT,
      deleted_at TEXT,
      payload_json TEXT NOT NULL
    , provider_instance_id TEXT, fork_run_ids_json TEXT);
CREATE TABLE orchestration_v2_projection_turn_item_counts (
      thread_id TEXT NOT NULL,
      run_key TEXT NOT NULL,
      item_count INTEGER NOT NULL,
      PRIMARY KEY (thread_id, run_key)
    ) WITHOUT ROWID
  ;
CREATE TABLE orchestration_v2_projection_turn_items (
      turn_item_id TEXT PRIMARY KEY,
      thread_id TEXT NOT NULL,
      run_id TEXT,
      node_id TEXT,
      provider_thread_id TEXT,
      provider_turn_id TEXT,
      parent_item_id TEXT,
      ordinal INTEGER NOT NULL,
      type TEXT NOT NULL,
      status TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      payload_json TEXT NOT NULL
    , inline_work_output INTEGER NOT NULL DEFAULT 0);
CREATE TABLE orchestration_v2_turn_item_positions (
      thread_id TEXT NOT NULL,
      turn_item_id TEXT NOT NULL,
      ordinal INTEGER NOT NULL,
      PRIMARY KEY (thread_id, turn_item_id),
      UNIQUE (thread_id, ordinal)
    );
CREATE TABLE projection_projects (
      project_id TEXT PRIMARY KEY,
      title TEXT NOT NULL,
      workspace_root TEXT NOT NULL,
      scripts_json TEXT NOT NULL,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      deleted_at TEXT
    , default_model_selection_json TEXT, default_thread_env_mode TEXT, favicon_path TEXT, auto_pull INTEGER NOT NULL DEFAULT 0, project_icon_json TEXT, pinned_at TEXT, archived_at TEXT, has_custom_title INTEGER NOT NULL DEFAULT 0, tracked_folders_json TEXT NOT NULL DEFAULT '[]');
CREATE TABLE provider_session_runtime (
      thread_id TEXT PRIMARY KEY,
      provider_name TEXT NOT NULL,
      adapter_key TEXT NOT NULL,
      runtime_mode TEXT NOT NULL DEFAULT 'full-access',
      status TEXT NOT NULL,
      last_seen_at TEXT NOT NULL,
      resume_cursor_json TEXT,
      runtime_payload_json TEXT
    , provider_instance_id TEXT);
CREATE TRIGGER orchestration_v2_message_search_delete
      AFTER DELETE ON orchestration_v2_projection_messages
      WHEN old.streaming = 0
      BEGIN
        DELETE FROM orchestration_v2_message_search WHERE rowid = old.rowid;
      END;
CREATE TRIGGER orchestration_v2_message_search_insert
      AFTER INSERT ON orchestration_v2_projection_messages
      WHEN 
  
  new.streaming = 0
  AND json_valid(new.payload_json)
  AND (
    new.role = 'assistant'
    OR (
      new.role = 'user'
      AND COALESCE(json_extract(new.payload_json, '$.createdBy'), 'user') = 'user'
    )
  )
  AND NOT EXISTS (
    SELECT 1 FROM orchestration_v2_projection_threads AS excluded_threads
    WHERE excluded_threads.thread_id = new.thread_id
      AND (
  excluded_threads.deleted_at IS NOT NULL
  OR excluded_threads.archived_at IS NOT NULL
  OR (
    json_valid(excluded_threads.payload_json) IS 1
    AND (
      json_extract(excluded_threads.payload_json, '$.lineage.relationshipToParent') IS 'subagent'
      OR json_extract(excluded_threads.payload_json, '$.lineage.sideChat') IS 1
      OR json_extract(excluded_threads.payload_json, '$.lineage.workflowStep') IS 1
      OR json_type(excluded_threads.payload_json, '$.delegatedFrom') IS 'object'
      OR json_extract(excluded_threads.payload_json, '$.handoff.state') IS 'departed'
    )
  )
)
  )

  AND 
  CASE
    WHEN NOT json_valid(new.payload_json) THEN NULL
    WHEN substr(json_extract(new.payload_json, '$.text'), 1, 11) = 'Ultrathink:' COLLATE NOCASE
      THEN ltrim(substr(json_extract(new.payload_json, '$.text'), 12), '	
                  　﻿')
    ELSE json_extract(new.payload_json, '$.text')
  END COLLATE BINARY <> '[User attached one or more files without additional text. Respond using the conversation context and the attached files.]'


      BEGIN
        INSERT INTO orchestration_v2_message_search (rowid, text)
        SELECT new.rowid, replace(replace(COALESCE(new.search_text, json_extract(new.payload_json, '$.text')), '’', ''''), '‘', '''')
        WHERE json_extract(new.payload_json, '$.text') IS NOT NULL;
      END;
CREATE TRIGGER orchestration_v2_message_search_thread_exclude
      AFTER UPDATE ON orchestration_v2_projection_threads
      WHEN NOT (
  old.deleted_at IS NOT NULL
  OR old.archived_at IS NOT NULL
  OR (
    json_valid(old.payload_json) IS 1
    AND (
      json_extract(old.payload_json, '$.lineage.relationshipToParent') IS 'subagent'
      OR json_extract(old.payload_json, '$.lineage.sideChat') IS 1
      OR json_extract(old.payload_json, '$.lineage.workflowStep') IS 1
      OR json_type(old.payload_json, '$.delegatedFrom') IS 'object'
      OR json_extract(old.payload_json, '$.handoff.state') IS 'departed'
    )
  )
)
        AND (
  new.deleted_at IS NOT NULL
  OR new.archived_at IS NOT NULL
  OR (
    json_valid(new.payload_json) IS 1
    AND (
      json_extract(new.payload_json, '$.lineage.relationshipToParent') IS 'subagent'
      OR json_extract(new.payload_json, '$.lineage.sideChat') IS 1
      OR json_extract(new.payload_json, '$.lineage.workflowStep') IS 1
      OR json_type(new.payload_json, '$.delegatedFrom') IS 'object'
      OR json_extract(new.payload_json, '$.handoff.state') IS 'departed'
    )
  )
)
      BEGIN
        DELETE FROM orchestration_v2_message_search
        WHERE rowid IN (
          SELECT messages.rowid
          FROM orchestration_v2_projection_messages AS messages
          WHERE messages.thread_id = new.thread_id
            AND messages.streaming = 0
        );
      END;
CREATE TRIGGER orchestration_v2_message_search_thread_include
      AFTER UPDATE ON orchestration_v2_projection_threads
      WHEN (
  old.deleted_at IS NOT NULL
  OR old.archived_at IS NOT NULL
  OR (
    json_valid(old.payload_json) IS 1
    AND (
      json_extract(old.payload_json, '$.lineage.relationshipToParent') IS 'subagent'
      OR json_extract(old.payload_json, '$.lineage.sideChat') IS 1
      OR json_extract(old.payload_json, '$.lineage.workflowStep') IS 1
      OR json_type(old.payload_json, '$.delegatedFrom') IS 'object'
      OR json_extract(old.payload_json, '$.handoff.state') IS 'departed'
    )
  )
)
        AND NOT (
  new.deleted_at IS NOT NULL
  OR new.archived_at IS NOT NULL
  OR (
    json_valid(new.payload_json) IS 1
    AND (
      json_extract(new.payload_json, '$.lineage.relationshipToParent') IS 'subagent'
      OR json_extract(new.payload_json, '$.lineage.sideChat') IS 1
      OR json_extract(new.payload_json, '$.lineage.workflowStep') IS 1
      OR json_type(new.payload_json, '$.delegatedFrom') IS 'object'
      OR json_extract(new.payload_json, '$.handoff.state') IS 'departed'
    )
  )
)
      BEGIN
        DELETE FROM orchestration_v2_message_search
        WHERE rowid IN (
          SELECT messages.rowid
          FROM orchestration_v2_projection_messages AS messages
          WHERE messages.thread_id = new.thread_id
            AND messages.streaming = 0
        );
        INSERT INTO orchestration_v2_message_search (rowid, text)
        SELECT messages.rowid, replace(replace(COALESCE(messages.search_text, json_extract(messages.payload_json, '$.text')), '’', ''''), '‘', '''')
        FROM orchestration_v2_projection_messages AS messages
        WHERE messages.thread_id = new.thread_id
          AND 
  
  messages.streaming = 0
  AND json_valid(messages.payload_json)
  AND (
    messages.role = 'assistant'
    OR (
      messages.role = 'user'
      AND COALESCE(json_extract(messages.payload_json, '$.createdBy'), 'user') = 'user'
    )
  )
  AND NOT EXISTS (
    SELECT 1 FROM orchestration_v2_projection_threads AS excluded_threads
    WHERE excluded_threads.thread_id = messages.thread_id
      AND (
  excluded_threads.deleted_at IS NOT NULL
  OR excluded_threads.archived_at IS NOT NULL
  OR (
    json_valid(excluded_threads.payload_json) IS 1
    AND (
      json_extract(excluded_threads.payload_json, '$.lineage.relationshipToParent') IS 'subagent'
      OR json_extract(excluded_threads.payload_json, '$.lineage.sideChat') IS 1
      OR json_extract(excluded_threads.payload_json, '$.lineage.workflowStep') IS 1
      OR json_type(excluded_threads.payload_json, '$.delegatedFrom') IS 'object'
      OR json_extract(excluded_threads.payload_json, '$.handoff.state') IS 'departed'
    )
  )
)
  )

  AND 
  CASE
    WHEN NOT json_valid(messages.payload_json) THEN NULL
    WHEN substr(json_extract(messages.payload_json, '$.text'), 1, 11) = 'Ultrathink:' COLLATE NOCASE
      THEN ltrim(substr(json_extract(messages.payload_json, '$.text'), 12), '	
                  　﻿')
    ELSE json_extract(messages.payload_json, '$.text')
  END COLLATE BINARY <> '[User attached one or more files without additional text. Respond using the conversation context and the attached files.]'


          AND json_extract(messages.payload_json, '$.text') IS NOT NULL;
      END;
CREATE TRIGGER orchestration_v2_message_search_update
      AFTER UPDATE ON orchestration_v2_projection_messages
      WHEN (old.streaming = 0 OR new.streaming = 0)
        AND (
          old.streaming IS NOT new.streaming
          OR old.role IS NOT new.role
          OR NOT (json_valid(old.payload_json) AND json_valid(new.payload_json))
          OR replace(replace(COALESCE(old.search_text, json_extract(old.payload_json, '$.text')), '’', ''''), '‘', '''') IS NOT replace(replace(COALESCE(new.search_text, json_extract(new.payload_json, '$.text')), '’', ''''), '‘', '''')
          OR json_extract(old.payload_json, '$.createdBy')
            IS NOT json_extract(new.payload_json, '$.createdBy')
        )
      BEGIN
        DELETE FROM orchestration_v2_message_search WHERE rowid = old.rowid AND old.streaming = 0;
        INSERT INTO orchestration_v2_message_search (rowid, text)
        SELECT new.rowid, replace(replace(COALESCE(new.search_text, json_extract(new.payload_json, '$.text')), '’', ''''), '‘', '''')
        WHERE 
  
  new.streaming = 0
  AND json_valid(new.payload_json)
  AND (
    new.role = 'assistant'
    OR (
      new.role = 'user'
      AND COALESCE(json_extract(new.payload_json, '$.createdBy'), 'user') = 'user'
    )
  )
  AND NOT EXISTS (
    SELECT 1 FROM orchestration_v2_projection_threads AS excluded_threads
    WHERE excluded_threads.thread_id = new.thread_id
      AND (
  excluded_threads.deleted_at IS NOT NULL
  OR excluded_threads.archived_at IS NOT NULL
  OR (
    json_valid(excluded_threads.payload_json) IS 1
    AND (
      json_extract(excluded_threads.payload_json, '$.lineage.relationshipToParent') IS 'subagent'
      OR json_extract(excluded_threads.payload_json, '$.lineage.sideChat') IS 1
      OR json_extract(excluded_threads.payload_json, '$.lineage.workflowStep') IS 1
      OR json_type(excluded_threads.payload_json, '$.delegatedFrom') IS 'object'
      OR json_extract(excluded_threads.payload_json, '$.handoff.state') IS 'departed'
    )
  )
)
  )

  AND 
  CASE
    WHEN NOT json_valid(new.payload_json) THEN NULL
    WHEN substr(json_extract(new.payload_json, '$.text'), 1, 11) = 'Ultrathink:' COLLATE NOCASE
      THEN ltrim(substr(json_extract(new.payload_json, '$.text'), 12), '	
                  　﻿')
    ELSE json_extract(new.payload_json, '$.text')
  END COLLATE BINARY <> '[User attached one or more files without additional text. Respond using the conversation context and the attached files.]'


          AND json_extract(new.payload_json, '$.text') IS NOT NULL;
      END;
CREATE TRIGGER orchestration_v2_thread_item_counts_count_delete
    AFTER DELETE ON orchestration_v2_projection_turn_item_counts
    WHEN old.run_key = ''
      OR EXISTS (SELECT 1 FROM orchestration_v2_projection_runs WHERE run_id = old.run_key)
    BEGIN
      UPDATE orchestration_v2_projection_thread_item_counts
      SET item_count = item_count - old.item_count
      WHERE thread_id = old.thread_id;
      DELETE FROM orchestration_v2_projection_thread_item_counts
      WHERE thread_id = old.thread_id AND item_count <= 0;
    END;
CREATE TRIGGER orchestration_v2_thread_item_counts_count_insert
    AFTER INSERT ON orchestration_v2_projection_turn_item_counts
    WHEN new.run_key = ''
      OR EXISTS (SELECT 1 FROM orchestration_v2_projection_runs WHERE run_id = new.run_key)
    BEGIN
      INSERT INTO orchestration_v2_projection_thread_item_counts (thread_id, item_count)
      VALUES (new.thread_id, new.item_count)
      ON CONFLICT (thread_id) DO UPDATE SET item_count = item_count + excluded.item_count;
    END;
CREATE TRIGGER orchestration_v2_thread_item_counts_count_update
    AFTER UPDATE ON orchestration_v2_projection_turn_item_counts
    BEGIN
      UPDATE orchestration_v2_projection_thread_item_counts
      SET item_count = item_count - old.item_count
      WHERE thread_id = old.thread_id
        AND (old.run_key = ''
          OR EXISTS (SELECT 1 FROM orchestration_v2_projection_runs WHERE run_id = old.run_key));
      INSERT INTO orchestration_v2_projection_thread_item_counts (thread_id, item_count)
      SELECT new.thread_id, new.item_count
      WHERE new.run_key = ''
        OR EXISTS (SELECT 1 FROM orchestration_v2_projection_runs WHERE run_id = new.run_key)
      ON CONFLICT (thread_id) DO UPDATE SET item_count = item_count + excluded.item_count;
      DELETE FROM orchestration_v2_projection_thread_item_counts
      WHERE thread_id = old.thread_id AND item_count <= 0;
    END;
CREATE TRIGGER orchestration_v2_thread_item_counts_run_delete
    AFTER DELETE ON orchestration_v2_projection_runs
    BEGIN
      UPDATE orchestration_v2_projection_thread_item_counts
      SET item_count = item_count - (
        SELECT COUNT(*)
        FROM orchestration_v2_projection_turn_items item
        WHERE item.run_id = old.run_id
          AND item.thread_id = orchestration_v2_projection_thread_item_counts.thread_id
      )
      WHERE thread_id IN (
        SELECT thread_id FROM orchestration_v2_projection_turn_items WHERE run_id = old.run_id
      );
      DELETE FROM orchestration_v2_projection_thread_item_counts
      WHERE item_count <= 0 AND thread_id IN (
        SELECT thread_id FROM orchestration_v2_projection_turn_items WHERE run_id = old.run_id
      );
    END;
CREATE TRIGGER orchestration_v2_thread_item_counts_run_insert
    AFTER INSERT ON orchestration_v2_projection_runs
    BEGIN
      INSERT INTO orchestration_v2_projection_thread_item_counts (thread_id, item_count)
      SELECT thread_id, COUNT(*)
      FROM orchestration_v2_projection_turn_items
      WHERE run_id = new.run_id
      GROUP BY thread_id
      ON CONFLICT (thread_id) DO UPDATE SET item_count = item_count + excluded.item_count;
    END;
CREATE TRIGGER orchestration_v2_turn_item_counts_delete
    AFTER DELETE ON orchestration_v2_projection_turn_items
    BEGIN
      UPDATE orchestration_v2_projection_turn_item_counts SET item_count = item_count - 1
      WHERE thread_id = old.thread_id AND run_key = COALESCE(old.run_id, '');
      DELETE FROM orchestration_v2_projection_turn_item_counts
      WHERE thread_id = old.thread_id AND run_key = COALESCE(old.run_id, '') AND item_count <= 0;
    END;
CREATE TRIGGER orchestration_v2_turn_item_counts_insert
    AFTER INSERT ON orchestration_v2_projection_turn_items
    BEGIN
      INSERT INTO orchestration_v2_projection_turn_item_counts (thread_id, run_key, item_count)
      VALUES (new.thread_id, COALESCE(new.run_id, ''), 1)
      ON CONFLICT (thread_id, run_key) DO UPDATE SET item_count = item_count + 1;
    END;
CREATE TRIGGER orchestration_v2_turn_item_counts_update
    AFTER UPDATE OF thread_id, run_id ON orchestration_v2_projection_turn_items
    WHEN old.thread_id IS NOT new.thread_id OR old.run_id IS NOT new.run_id
    BEGIN
      UPDATE orchestration_v2_projection_turn_item_counts SET item_count = item_count - 1
      WHERE thread_id = old.thread_id AND run_key = COALESCE(old.run_id, '');
      DELETE FROM orchestration_v2_projection_turn_item_counts
      WHERE thread_id = old.thread_id AND run_key = COALESCE(old.run_id, '') AND item_count <= 0;
      INSERT INTO orchestration_v2_projection_turn_item_counts (thread_id, run_key, item_count)
      VALUES (new.thread_id, COALESCE(new.run_id, ''), 1)
      ON CONFLICT (thread_id, run_key) DO UPDATE SET item_count = item_count + 1;
    END;
INSERT INTO effect_sql_migrations(migration_id,name) VALUES(130,'CleanMessageSearchIndex');
INSERT INTO orchestration_v2_projection_metadata(projection_name,last_sequence,schema_version,updated_at) VALUES('thread-projections',0,2,'0');
