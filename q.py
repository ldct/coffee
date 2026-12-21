"""Run SQL against one country's POIs from the master (table `pois`, see build_pois.py) with the venv's DuckDB.
Usage: q.py [CC] 'SQL; SQL; ...'  (CC defaults to us; prints the last result). CC=all for the whole world."""
import sys, duckdb
cc, sql = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else ("us", sys.argv[1])
con = duckdb.connect()
con.execute(f"CREATE VIEW pois AS SELECT * FROM read_parquet('data/pois/{'*' if cc == 'all' else 'cc=' + cc}/*.parquet', hive_partitioning={'true' if cc == 'all' else 'false'})")
stmts = [s for s in sql.split(";\n") if s.strip()]
for s in stmts[:-1]: con.execute(s)
con.sql(stmts[-1]).show(max_rows=200, max_width=250)
