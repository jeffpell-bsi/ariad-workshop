-- =============================================================================
-- File:        active_connected_users.sql
-- Description: Oracle RDBMS queries to list all currently connected and active
--              users. Requires SELECT privilege on V$SESSION and V$SQL dynamic
--              performance views (available in all Oracle editions 11g+).
-- JIRA:        ADP-285 — Test Ariad with a different route
-- Author:      Jeff Pell
-- Created:     2026-06-30
-- =============================================================================

-- ---------------------------------------------------------------------------
-- Query 1: All Currently Connected Sessions
-- ---------------------------------------------------------------------------
-- Lists every session currently connected to the Oracle instance, including
-- background processes (filtered out by default). Shows username, session ID,
-- serial number, status, machine, program, logon time, and last call time.
-- ---------------------------------------------------------------------------
SELECT
    s.username          AS db_username,
    s.sid               AS session_id,
    s.serial#           AS serial_num,
    s.status            AS session_status,
    s.osuser            AS os_username,
    s.machine           AS client_machine,
    s.program           AS client_program,
    s.module            AS client_module,
    s.logon_time        AS logon_time,
    s.last_call_et      AS seconds_since_last_call,
    s.sql_id            AS current_sql_id,
    s.type              AS session_type
FROM
    v$session s
WHERE
    s.type = 'USER'
ORDER BY
    s.username ASC,
    s.logon_time DESC;


-- ---------------------------------------------------------------------------
-- Query 2: Active Sessions with Current SQL Text
-- ---------------------------------------------------------------------------
-- Lists only sessions that are currently ACTIVE (executing SQL), joined with
-- V$SQL to retrieve the actual SQL text being executed. Useful for identifying
-- long-running or resource-intensive queries.
-- ---------------------------------------------------------------------------
SELECT
    s.username          AS db_username,
    s.sid               AS session_id,
    s.serial#           AS serial_num,
    s.status            AS session_status,
    s.osuser            AS os_username,
    s.machine           AS client_machine,
    s.program           AS client_program,
    s.module            AS client_module,
    s.logon_time        AS logon_time,
    s.last_call_et      AS seconds_in_current_call,
    s.sql_id            AS current_sql_id,
    q.sql_text          AS current_sql_text,
    q.elapsed_time      AS sql_elapsed_microseconds,
    q.executions        AS sql_execution_count,
    s.wait_class        AS current_wait_class,
    s.event             AS current_wait_event,
    s.seconds_in_wait   AS seconds_in_wait,
    s.state             AS wait_state
FROM
    v$session s
    LEFT JOIN v$sql q
        ON s.sql_id = q.sql_id
        AND s.sql_child_number = q.child_number
WHERE
    s.type   = 'USER'
    AND s.status = 'ACTIVE'
ORDER BY
    s.last_call_et DESC,
    s.username ASC;


-- ---------------------------------------------------------------------------
-- Query 3: Connected User Summary (Aggregated)
-- ---------------------------------------------------------------------------
-- Provides a per-user summary showing the count of total sessions, active
-- sessions, and inactive sessions. Useful for a quick overview of who is
-- connected and how many resources they are consuming.
-- ---------------------------------------------------------------------------
SELECT
    s.username                                          AS db_username,
    COUNT(*)                                            AS total_sessions,
    SUM(CASE WHEN s.status = 'ACTIVE' THEN 1 ELSE 0 END)   AS active_sessions,
    SUM(CASE WHEN s.status = 'INACTIVE' THEN 1 ELSE 0 END) AS inactive_sessions,
    SUM(CASE WHEN s.status = 'KILLED' THEN 1 ELSE 0 END)   AS killed_sessions,
    MIN(s.logon_time)                                   AS earliest_logon,
    MAX(s.logon_time)                                   AS latest_logon,
    MAX(s.last_call_et)                                 AS max_idle_seconds
FROM
    v$session s
WHERE
    s.type = 'USER'
    AND s.username IS NOT NULL
GROUP BY
    s.username
ORDER BY
    active_sessions DESC,
    total_sessions DESC;
