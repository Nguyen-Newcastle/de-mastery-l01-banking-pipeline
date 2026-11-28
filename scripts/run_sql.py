"""Execute the candidate's SQL query against the prepared DuckDB file."""
from pathlib import Path
import csv
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "warehouse.duckdb"
QUERY_FILE = ROOT / "sql" / "assessment.sql"
OUTPUT = ROOT / "output" / "sql_daily_net.csv"

if not DB.exists():
    raise SystemExit("Run python scripts/load_to_duckdb.py first")
query = QUERY_FILE.read_text(encoding="utf-8")
if not any(line.strip().lower().startswith(("select", "with")) for line in query.splitlines()):
    raise SystemExit("Fill in sql/assessment.sql first")
with duckdb.connect(str(DB), read_only=True) as con:
    result = con.execute(query)
    names = [d[0] for d in result.description]
    rows = result.fetchall()
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
with OUTPUT.open("w", newline="", encoding="utf-8") as fh:
    writer = csv.writer(fh)
    writer.writerow(names)
    writer.writerows(rows)
print(f"Saved {len(rows)} report rows to {OUTPUT}")
