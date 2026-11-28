"""Load immutable input CSVs into a local DuckDB database."""
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "warehouse.duckdb"

with duckdb.connect(str(DB)) as con:
    con.execute(
        "CREATE OR REPLACE TABLE raw_payment_events AS "
        "SELECT * FROM read_csv(?, header=true, all_varchar=true)",
        [str(ROOT / "data" / "payment_events.csv")],
    )
    con.execute(
        "CREATE OR REPLACE TABLE dim_accounts AS "
        "SELECT * FROM read_csv(?, header=true, all_varchar=true)",
        [str(ROOT / "data" / "accounts.csv")],
    )
    n_events = con.execute("SELECT COUNT(*) FROM raw_payment_events").fetchone()[0]
    n_accounts = con.execute("SELECT COUNT(*) FROM dim_accounts").fetchone()[0]
print(f"Loaded {n_events} source events and {n_accounts} accounts into {DB}")
