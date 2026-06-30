"""Oracle RDBMS utilities for listing connected and active database users.

This module provides SQL query constants and helper functions for querying
Oracle's V$SESSION and V$SQL dynamic performance views to report on currently
connected and active users.

JIRA: ADP-285 — Test Ariad with a different route
Author: Jeff Pell
Created: 2026-06-30

Requirements:
    - Oracle 11g or later
    - SELECT privilege on V$SESSION and V$SQL dynamic performance views
    - Python 3.10+
    - oracledb (python-oracledb) or cx_Oracle driver

Usage:
    >>> from ariad_workshop.oracle_users import get_connected_users_sql
    >>> sql = get_connected_users_sql()
    >>> # Execute `sql` against an Oracle connection

    >>> from ariad_workshop.oracle_users import fetch_connected_users
    >>> rows = fetch_connected_users(connection)  # pass an oracledb Connection
"""

from __future__ import annotations

import importlib.resources as _resources
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    pass  # reserved for oracledb type hints when available

# ---------------------------------------------------------------------------
# SQL directory path
# ---------------------------------------------------------------------------
_SQL_DIR = Path(__file__).resolve().parent.parent.parent / "sql" / "oracle"

# ---------------------------------------------------------------------------
# SQL Constants
# ---------------------------------------------------------------------------

CONNECTED_SESSIONS_SQL: str = """\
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
    s.logon_time DESC
"""

ACTIVE_SESSIONS_SQL: str = """\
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
    s.username ASC
"""

USER_SUMMARY_SQL: str = """\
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
    total_sessions DESC
"""

# ---------------------------------------------------------------------------
# Mapping of query names to SQL constants
# ---------------------------------------------------------------------------
_QUERY_MAP: dict[str, str] = {
    "connected_sessions": CONNECTED_SESSIONS_SQL,
    "active_sessions": ACTIVE_SESSIONS_SQL,
    "user_summary": USER_SUMMARY_SQL,
}


# ---------------------------------------------------------------------------
# Public getter functions
# ---------------------------------------------------------------------------

def get_connected_users_sql() -> str:
    """Return the SQL query for all currently connected user sessions.

    Returns:
        str: SQL query string ready to execute against an Oracle connection.
    """
    return CONNECTED_SESSIONS_SQL


def get_active_users_sql() -> str:
    """Return the SQL query for currently active sessions with SQL text.

    Returns:
        str: SQL query string that joins V$SESSION with V$SQL.
    """
    return ACTIVE_SESSIONS_SQL


def get_user_summary_sql() -> str:
    """Return the SQL query for a per-user session summary.

    Returns:
        str: SQL query string with aggregated session counts per user.
    """
    return USER_SUMMARY_SQL


def get_sql_by_name(query_name: str) -> str:
    """Return a SQL query by its registered name.

    Args:
        query_name: One of 'connected_sessions', 'active_sessions', or
            'user_summary'.

    Returns:
        str: The corresponding SQL query string.

    Raises:
        KeyError: If *query_name* is not a recognized query name.
    """
    try:
        return _QUERY_MAP[query_name]
    except KeyError:
        available = ", ".join(sorted(_QUERY_MAP.keys()))
        raise KeyError(
            f"Unknown query name '{query_name}'. "
            f"Available queries: {available}"
        ) from None


def list_available_queries() -> list[str]:
    """Return a sorted list of all available query names.

    Returns:
        list[str]: Sorted query name strings.
    """
    return sorted(_QUERY_MAP.keys())


def get_sql_file_path() -> Path:
    """Return the path to the standalone Oracle SQL script file.

    Returns:
        Path: Absolute path to ``sql/oracle/active_connected_users.sql``.

    Raises:
        FileNotFoundError: If the SQL file does not exist at the expected path.
    """
    sql_file = _SQL_DIR / "active_connected_users.sql"
    if not sql_file.exists():
        raise FileNotFoundError(
            f"Oracle SQL script not found at expected path: {sql_file}"
        )
    return sql_file


def read_sql_file() -> str:
    """Read and return the full contents of the Oracle SQL script file.

    Returns:
        str: The complete SQL file contents.

    Raises:
        FileNotFoundError: If the SQL file does not exist.
    """
    return get_sql_file_path().read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Database execution helpers (require oracledb / cx_Oracle)
# ---------------------------------------------------------------------------

def fetch_connected_users(connection: Any) -> list[dict[str, Any]]:
    """Execute the connected-sessions query and return results as dicts.

    Args:
        connection: An ``oracledb.Connection`` (or ``cx_Oracle.Connection``).

    Returns:
        list[dict[str, Any]]: Each row as a dict keyed by lowercase column name.
    """
    return _execute_query(connection, CONNECTED_SESSIONS_SQL)


def fetch_active_users(connection: Any) -> list[dict[str, Any]]:
    """Execute the active-sessions query and return results as dicts.

    Args:
        connection: An ``oracledb.Connection`` (or ``cx_Oracle.Connection``).

    Returns:
        list[dict[str, Any]]: Each row as a dict keyed by lowercase column name.
    """
    return _execute_query(connection, ACTIVE_SESSIONS_SQL)


def fetch_user_summary(connection: Any) -> list[dict[str, Any]]:
    """Execute the user-summary query and return results as dicts.

    Args:
        connection: An ``oracledb.Connection`` (or ``cx_Oracle.Connection``).

    Returns:
        list[dict[str, Any]]: Each row as a dict keyed by lowercase column name.
    """
    return _execute_query(connection, USER_SUMMARY_SQL)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _execute_query(connection: Any, sql: str) -> list[dict[str, Any]]:
    """Execute a SQL query and return rows as a list of dicts.

    Args:
        connection: An open Oracle database connection.
        sql: The SQL query to execute.

    Returns:
        list[dict[str, Any]]: Query results.
    """
    with connection.cursor() as cursor:
        cursor.execute(sql)
        columns = [col[0].lower() for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
