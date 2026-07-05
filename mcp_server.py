"""
MCP server — exposes the Supabase Superstore star schema to the AI agent.
IT 501 Business Intelligence — Final Project

Three tools are exposed over the Model Context Protocol:

    list_tables()               -> names + row counts of all tables
    describe_table(table_name)  -> columns, types, and foreign keys
    run_query(sql)              -> executes a read-only SELECT and
                                    returns rows as JSON

Design choices:
    - Only SELECT statements are allowed. Any other statement type
      is rejected before it reaches the database.
    - Queries run through a Postgres role that only has SELECT
      grants (see schema.sql row-level security policies), so even
      a successful prompt-injection attempt cannot modify data.
    - A LIMIT is enforced server-side to stop the agent from
      accidentally pulling the whole fact table into the chat.

Run with:  python mcp_server.py
"""

import json
import os
import re

import psycopg2
import psycopg2.extras
from mcp.server.fastmcp import FastMCP

DB_URL = os.environ["SUPABASE_DB_URL"]
MAX_ROWS = 500

mcp = FastMCP("superstore-bi-agent")

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|grant|revoke|create)\b",
    re.IGNORECASE,
)


def get_connection():
    return psycopg2.connect(DB_URL)


@mcp.tool()
def list_tables() -> str:
    """List every table in the warehouse with its approximate row count."""
    query = """
        select relname as table_name, n_live_tup as approx_rows
        from pg_stat_user_tables
        order by relname;
    """
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()
    return json.dumps([{"table": r[0], "approx_rows": r[1]} for r in rows], indent=2)


@mcp.tool()
def describe_table(table_name: str) -> str:
    """Return column names, data types, and foreign keys for a table."""
    columns_query = """
        select column_name, data_type, is_nullable
        from information_schema.columns
        where table_name = %s
        order by ordinal_position;
    """
    fk_query = """
        select
            kcu.column_name,
            ccu.table_name  as references_table,
            ccu.column_name as references_column
        from information_schema.table_constraints tc
        join information_schema.key_column_usage kcu
            on tc.constraint_name = kcu.constraint_name
        join information_schema.constraint_column_usage ccu
            on tc.constraint_name = ccu.constraint_name
        where tc.constraint_type = 'FOREIGN KEY' and tc.table_name = %s;
    """
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(columns_query, (table_name,))
        columns = cur.fetchall()
        cur.execute(fk_query, (table_name,))
        fks = cur.fetchall()

    return json.dumps({
        "table": table_name,
        "columns": [{"name": c[0], "type": c[1], "nullable": c[2]} for c in columns],
        "foreign_keys": [
            {"column": f[0], "references_table": f[1], "references_column": f[2]}
            for f in fks
        ],
    }, indent=2)


@mcp.tool()
def run_query(sql: str) -> str:
    """Execute a read-only SELECT query against the warehouse and return rows as JSON.

    Only single SELECT statements are accepted. The server appends a row
    limit automatically if the query does not already have one.
    """
    stripped = sql.strip().rstrip(";")

    if not stripped.lower().startswith("select"):
        return json.dumps({"error": "Only SELECT statements are allowed."})

    if FORBIDDEN.search(stripped):
        return json.dumps({"error": "Query contains a disallowed keyword."})

    if "limit" not in stripped.lower():
        stripped += f" limit {MAX_ROWS}"

    try:
        with get_connection() as conn, conn.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        ) as cur:
            cur.execute(stripped)
            rows = cur.fetchall()
        return json.dumps(rows, indent=2, default=str)
    except Exception as exc:
        return json.dumps({"error": str(exc)})


if __name__ == "__main__":
    mcp.run(transport="stdio")
