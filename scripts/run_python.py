"""Run the candidate's Python ETL."""
from pathlib import Path
from src.pipeline import build_daily_report

ROOT = Path(__file__).resolve().parents[1]
build_daily_report(
    ROOT / "data" / "payment_events.csv",
    ROOT / "data" / "accounts.csv",
    ROOT / "output",
)
print("Saved output/daily_net.csv and output/rejects.csv")
