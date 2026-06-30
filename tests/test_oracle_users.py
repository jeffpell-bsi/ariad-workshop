"""Unit tests for ariad_workshop.oracle_users module.

These tests validate the SQL query constants, getter functions, query registry,
and database execution helpers (using mocked Oracle connections).

JIRA: ADP-285
Author: Jeff Pell
Created: 2026-06-30
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from ariad_workshop.oracle_users import (
    ACTIVE_SESSIONS_SQL,
    CONNECTED_SESSIONS_SQL,
    USER_SUMMARY_SQL,
    _QUERY_MAP,
    fetch_active_users,
    fetch_connected_users,
    fetch_user_summary,
    get_active_users_sql,
    get_connected_users_sql,
    get_sql_by_name,
    get_sql_file_path,
    get_user_summary_sql,
    list_available_queries,
    read_sql_file,
)


# ==========================================================================
# Test Class 1: SQL Query Constants & Structure
# ==========================================================================
class TestSQLQueryConstants:
    """Verify that the SQL query constants are well-formed Oracle SQL."""

    def test_connected_sessions_sql_selects_from_v_session(self) -> None:
        """CONNECTED_SESSIONS_SQL must query V$SESSION."""
        assert "v$session" in CONNECTED_SESSIONS_SQL.lower()

    def test_connected_sessions_sql_filters_user_type(self) -> None:
        """CONNECTED_SESSIONS_SQL must filter to USER session type."""
        assert "s.type = 'USER'" in CONNECTED_SESSIONS_SQL

    def test_connected_sessions_sql_selects_key_columns(self) -> None:
        """CONNECTED_SESSIONS_SQL must include essential columns."""
        sql_lower = CONNECTED_SESSIONS_SQL.lower()
        for column in ["username", "sid", "serial#", "status", "logon_time"]:
            assert column in sql_lower, f"Missing column: {column}"

    def test_active_sessions_sql_joins_v_sql(self) -> None:
        """ACTIVE_SESSIONS_SQL must join V$SESSION with V$SQL."""
        sql_lower = ACTIVE_SESSIONS_SQL.lower()
        assert "v$session" in sql_lower
        assert "v$sql" in sql_lower
        assert "join" in sql_lower

    def test_active_sessions_sql_filters_active_status(self) -> None:
        """ACTIVE_SESSIONS_SQL must filter to ACTIVE sessions only."""
        assert "s.status = 'ACTIVE'" in ACTIVE_SESSIONS_SQL

    def test_active_sessions_sql_includes_sql_text(self) -> None:
        """ACTIVE_SESSIONS_SQL must select the current SQL text."""
        assert "sql_text" in ACTIVE_SESSIONS_SQL.lower()

    def test_user_summary_sql_uses_group_by(self) -> None:
        """USER_SUMMARY_SQL must aggregate results per user."""
        sql_lower = USER_SUMMARY_SQL.lower()
        assert "group by" in sql_lower
        assert "count(*)" in sql_lower

    def test_user_summary_sql_counts_active_and_inactive(self) -> None:
        """USER_SUMMARY_SQL must count both active and inactive sessions."""
        sql_lower = USER_SUMMARY_SQL.lower()
        assert "active" in sql_lower
        assert "inactive" in sql_lower

    def test_all_queries_are_non_empty_strings(self) -> None:
        """All SQL constants must be non-empty strings."""
        for name, sql in _QUERY_MAP.items():
            assert isinstance(sql, str), f"{name} is not a string"
            assert len(sql.strip()) > 0, f"{name} is empty"

    def test_all_queries_start_with_select(self) -> None:
        """All SQL constants must start with a SELECT statement."""
        for name, sql in _QUERY_MAP.items():
            assert sql.strip().upper().startswith("SELECT"), (
                f"{name} does not start with SELECT"
            )


# ==========================================================================
# Test Class 2: Getter Functions & Query Registry
# ==========================================================================
class TestGetterFunctions:
    """Verify getter functions and the query name registry."""

    def test_get_connected_users_sql_returns_correct_constant(self) -> None:
        """get_connected_users_sql() must return CONNECTED_SESSIONS_SQL."""
        assert get_connected_users_sql() is CONNECTED_SESSIONS_SQL

    def test_get_active_users_sql_returns_correct_constant(self) -> None:
        """get_active_users_sql() must return ACTIVE_SESSIONS_SQL."""
        assert get_active_users_sql() is ACTIVE_SESSIONS_SQL

    def test_get_user_summary_sql_returns_correct_constant(self) -> None:
        """get_user_summary_sql() must return USER_SUMMARY_SQL."""
        assert get_user_summary_sql() is USER_SUMMARY_SQL

    def test_get_sql_by_name_connected_sessions(self) -> None:
        """get_sql_by_name('connected_sessions') returns the right SQL."""
        assert get_sql_by_name("connected_sessions") is CONNECTED_SESSIONS_SQL

    def test_get_sql_by_name_active_sessions(self) -> None:
        """get_sql_by_name('active_sessions') returns the right SQL."""
        assert get_sql_by_name("active_sessions") is ACTIVE_SESSIONS_SQL

    def test_get_sql_by_name_user_summary(self) -> None:
        """get_sql_by_name('user_summary') returns the right SQL."""
        assert get_sql_by_name("user_summary") is USER_SUMMARY_SQL

    def test_get_sql_by_name_invalid_raises_key_error(self) -> None:
        """get_sql_by_name() must raise KeyError for unknown names."""
        with pytest.raises(KeyError, match="Unknown query name"):
            get_sql_by_name("nonexistent_query")

    def test_list_available_queries_returns_sorted_names(self) -> None:
        """list_available_queries() must return sorted query names."""
        names = list_available_queries()
        assert names == sorted(names)
        assert set(names) == {"active_sessions", "connected_sessions", "user_summary"}


# ==========================================================================
# Test Class 3: Database Execution Helpers (Mocked)
# ==========================================================================
class TestDatabaseHelpers:
    """Verify fetch functions using a mocked Oracle connection."""

    @staticmethod
    def _make_mock_connection(
        columns: list[tuple[str, ...]],
        rows: list[tuple[Any, ...]],
    ) -> MagicMock:
        """Create a mock connection with cursor that returns given data."""
        mock_cursor = MagicMock()
        mock_cursor.description = columns
        mock_cursor.fetchall.return_value = rows
        mock_cursor.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cursor.__exit__ = MagicMock(return_value=False)

        mock_conn = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        return mock_conn

    def test_fetch_connected_users_returns_list_of_dicts(self) -> None:
        """fetch_connected_users() must return a list of dicts."""
        columns = [
            ("DB_USERNAME",), ("SESSION_ID",), ("SERIAL_NUM",),
            ("SESSION_STATUS",), ("OS_USERNAME",), ("CLIENT_MACHINE",),
            ("CLIENT_PROGRAM",), ("CLIENT_MODULE",), ("LOGON_TIME",),
            ("SECONDS_SINCE_LAST_CALL",), ("CURRENT_SQL_ID",),
            ("SESSION_TYPE",),
        ]
        rows = [
            ("SCOTT", 42, 12345, "ACTIVE", "scott", "workstation1",
             "sqlplus.exe", "SQL*Plus", "2026-06-30 10:00:00", 5, "abc123",
             "USER"),
        ]
        conn = self._make_mock_connection(columns, rows)
        result = fetch_connected_users(conn)

        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["db_username"] == "SCOTT"
        assert result[0]["session_id"] == 42

    def test_fetch_active_users_returns_list_of_dicts(self) -> None:
        """fetch_active_users() must return a list of dicts."""
        columns = [
            ("DB_USERNAME",), ("SESSION_ID",), ("SERIAL_NUM",),
            ("SESSION_STATUS",), ("OS_USERNAME",), ("CLIENT_MACHINE",),
            ("CLIENT_PROGRAM",), ("CLIENT_MODULE",), ("LOGON_TIME",),
            ("SECONDS_IN_CURRENT_CALL",), ("CURRENT_SQL_ID",),
            ("CURRENT_SQL_TEXT",), ("SQL_ELAPSED_MICROSECONDS",),
            ("SQL_EXECUTION_COUNT",), ("CURRENT_WAIT_CLASS",),
            ("CURRENT_WAIT_EVENT",), ("SECONDS_IN_WAIT",),
            ("WAIT_STATE",),
        ]
        rows = [
            ("HR", 99, 54321, "ACTIVE", "hr_user", "appserver1",
             "java.exe", "HR Module", "2026-06-30 09:00:00", 120,
             "xyz789", "SELECT * FROM employees", 5000000, 3,
             "CPU", "CPU wait", 0, "WAITED SHORT TIME"),
        ]
        conn = self._make_mock_connection(columns, rows)
        result = fetch_active_users(conn)

        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["db_username"] == "HR"
        assert result[0]["current_sql_text"] == "SELECT * FROM employees"

    def test_fetch_user_summary_returns_list_of_dicts(self) -> None:
        """fetch_user_summary() must return a list of dicts."""
        columns = [
            ("DB_USERNAME",), ("TOTAL_SESSIONS",), ("ACTIVE_SESSIONS",),
            ("INACTIVE_SESSIONS",), ("KILLED_SESSIONS",),
            ("EARLIEST_LOGON",), ("LATEST_LOGON",), ("MAX_IDLE_SECONDS",),
        ]
        rows = [
            ("SCOTT", 5, 2, 3, 0, "2026-06-30 08:00:00",
             "2026-06-30 10:00:00", 3600),
            ("HR", 3, 1, 2, 0, "2026-06-30 09:00:00",
             "2026-06-30 09:30:00", 1800),
        ]
        conn = self._make_mock_connection(columns, rows)
        result = fetch_user_summary(conn)

        assert isinstance(result, list)
        assert len(result) == 2
        assert result[0]["db_username"] == "SCOTT"
        assert result[0]["total_sessions"] == 5
        assert result[1]["active_sessions"] == 1

    def test_fetch_returns_empty_list_when_no_rows(self) -> None:
        """fetch_*() functions must return an empty list when no data."""
        columns = [("DB_USERNAME",), ("SESSION_ID",)]
        conn = self._make_mock_connection(columns, [])
        result = fetch_connected_users(conn)
        assert result == []

    def test_fetch_connected_users_calls_cursor_execute(self) -> None:
        """fetch_connected_users() must call cursor.execute with correct SQL."""
        columns = [("DB_USERNAME",)]
        conn = self._make_mock_connection(columns, [])
        fetch_connected_users(conn)

        cursor = conn.cursor.return_value.__enter__.return_value
        cursor.execute.assert_called_once_with(CONNECTED_SESSIONS_SQL)
