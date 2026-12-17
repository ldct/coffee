"""Run SQL against data/us.duckdb with the venv's DuckDB (the CLI is older). Usage: q.py 'SQL; SQL; ...'  (prints last result)"""
import sys, duckdb
con = duckdb.connect("data/us.duckdb")
stmts = [s for s in sys.argv[1].split(";\n") if s.strip()]
for s in stmts[:-1]: con.execute(s)
con.sql(stmts[-1]).show(max_rows=200, max_width=250)
