# Ariad Workshop

Oracle SQL utilities and Python wrappers for database administration tasks.

## Overview

This project provides Oracle RDBMS queries and a Python wrapper module for listing all currently connected and active database users. It leverages Oracle's `V$SESSION` and `V$SQL` dynamic performance views, available in all Oracle editions 11g and later.

**JIRA:** ADP-285 — Test Ariad with a different route

## Features

### Oracle SQL Queries

Three production-ready queries are provided in [`sql/oracle/active_connected_users.sql`](sql/oracle/active_connected_users.sql):

| Query | Description |
|-------|-------------|
| **Connected Sessions** | Lists every user session currently connected to the Oracle instance with session ID, status, machine, program, and logon time |
| **Active Sessions** | Lists only `ACTIVE` sessions joined with `V$SQL` to show the SQL text being executed, wait class, and elapsed time |
| **User Summary** | Aggregated per-user summary showing total, active, inactive, and killed session counts |

### Python Module

The [`src/ariad_workshop/oracle_users.py`](src/ariad_workshop/oracle_users.py) module provides:

- **SQL Constants** — `CONNECTED_SESSIONS_SQL`, `ACTIVE_SESSIONS_SQL`, `USER_SUMMARY_SQL`
- **Getter Functions** — `get_connected_users_sql()`, `get_active_users_sql()`, `get_user_summary_sql()`
- **Query Registry** — `get_sql_by_name(name)`, `list_available_queries()`
- **File Utilities** — `get_sql_file_path()`, `read_sql_file()`
- **Database Helpers** — `fetch_connected_users(conn)`, `fetch_active_users(conn)`, `fetch_user_summary(conn)`

## Prerequisites

- **Oracle Database** 11g or later
- **Database Privileges**: `SELECT` on `V$SESSION` and `V$SQL` dynamic performance views
- **Python** 3.10+
- **Oracle Driver** (optional, for Python execution): `oracledb` or `cx_Oracle`

## Installation

```bash
# Clone the repository
git clone https://github.com/jeffpell-bsi/ariad-workshop.git
cd ariad-workshop

# Install with development dependencies
pip install -e ".[dev]"

# Install with Oracle driver support
pip install -e ".[oracle]"

# Install with both
pip install -e ".[dev,oracle]"
```

## Usage

### Direct SQL Execution

Copy and run the queries from `sql/oracle/active_connected_users.sql` in any Oracle SQL client (SQL*Plus, SQL Developer, DBeaver, etc.):

```sql
-- Run in SQL*Plus or SQL Developer
@sql/oracle/active_connected_users.sql
```

### Python — Get SQL Strings

```python
from ariad_workshop.oracle_users import get_connected_users_sql, get_active_users_sql

# Get the SQL string for all connected sessions
sql = get_connected_users_sql()
print(sql)

# List all available query names
from ariad_workshop.oracle_users import list_available_queries
print(list_available_queries())
# ['active_sessions', 'connected_sessions', 'user_summary']

# Get SQL by name
from ariad_workshop.oracle_users import get_sql_by_name
sql = get_sql_by_name("user_summary")
```

### Python — Execute Against Oracle

```python
import oracledb
from ariad_workshop.oracle_users import (
    fetch_connected_users,
    fetch_active_users,
    fetch_user_summary,
)

# Connect to Oracle
connection = oracledb.connect(
    user="your_user",
    password="your_password",
    dsn="hostname:1521/service_name"
)

# Fetch all connected users
users = fetch_connected_users(connection)
for user in users:
    print(f"{user['db_username']} - {user['session_status']} - {user['client_machine']}")

# Fetch only active sessions with their SQL text
active = fetch_active_users(connection)
for session in active:
    print(f"{session['db_username']}: {session['current_sql_text']}")

# Get a per-user summary
summary = fetch_user_summary(connection)
for row in summary:
    print(f"{row['db_username']}: {row['total_sessions']} total, {row['active_sessions']} active")

connection.close()
```

## Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=ariad_workshop --cov-report=term-missing

# Run a specific test class
pytest tests/test_oracle_users.py::TestSQLQueryConstants -v
pytest tests/test_oracle_users.py::TestGetterFunctions -v
pytest tests/test_oracle_users.py::TestDatabaseHelpers -v
```

## Project Structure

```
ariad-workshop/
├── pyproject.toml                          # Project metadata & dependencies
├── README.md                               # This file
├── sql/
│   └── oracle/
│       └── active_connected_users.sql      # Standalone Oracle SQL script
├── src/
│   └── ariad_workshop/
│       ├── __init__.py                     # Package init
│       └── oracle_users.py                 # Python wrapper module
└── tests/
    ├── __init__.py
    └── test_oracle_users.py                # Unit tests (13 test cases)
```

## Oracle Permissions

To use these queries, the database user must have `SELECT` privilege on the dynamic performance views:

```sql
-- Grant as SYS or a DBA user
GRANT SELECT ON V_$SESSION TO your_user;
GRANT SELECT ON V_$SQL TO your_user;
```

> **Note:** The underlying objects use underscores (`V_$SESSION`), while the public synonyms use dollar signs (`V$SESSION`). Both work in SQL queries, but `GRANT` statements require the underscore form.

## License

MIT