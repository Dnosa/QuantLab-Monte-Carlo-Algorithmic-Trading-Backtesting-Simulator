"""Bulk-import local OHLCV CSV files into a QuantLab user's Dataset Library.

Runs every file through `app.services.market_data.process_upload` (validation, raw preservation,
Parquet conversion, and PostgreSQL metadata registration) and skips filenames already present
for that user so re-runs are idempotent.

Usage (inside backend/ or quantlab-backend container):
  python scripts/import_market_data.py --email user@example.com --dir ../data/market_data
"""

import argparse
import asyncio
import re
import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import async_session_factory, engine  # noqa: E402
from app.models.dataset import HistoricalDataset  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.market_data import process_upload  # noqa: E402

UUID_RAW_RE = re.compile(r"^[0-9a-fA-F-]{36}_raw_")


def clean_basename(path_str: str | None) -> str:
    if not path_str:
        return ""
    base = Path(path_str.replace("\\", "/")).name
    return UUID_RAW_RE.sub("", base)


async def run_import(email: str, directory: Path, include_raw_invalid_1d: bool = False) -> int:
    if not directory.is_dir():
        raise SystemExit(f"Directory not found: {directory}")

    csv_files = sorted(directory.glob("*.csv"))
    if not csv_files:
        raise SystemExit(f"No .csv files found in {directory}")

    repaired_stems = {
        f.name.replace("_1d_repaired.csv", "")
        for f in csv_files
        if f.name.endswith("_1d_repaired.csv")
    }

    async with async_session_factory() as db:
        user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if user is None:
            raise SystemExit(f"User not found in database: {email}")

        existing_rows = (
            await db.execute(
                select(HistoricalDataset.original_file_path).where(HistoricalDataset.user_id == user.id)
            )
        ).scalars().all()
        existing_names = {clean_basename(p) for p in existing_rows if p}

        imported = 0
        skipped = 0
        for csv_path in csv_files:
            # When both FOO_1d.csv (raw Yahoo with OHLC glitches) and FOO_1d_repaired.csv exist,
            # import only the usable repaired variant unless explicitly asked for raw invalid files.
            if (
                not include_raw_invalid_1d
                and csv_path.name.endswith("_1d.csv")
                and csv_path.name.replace("_1d.csv", "") in repaired_stems
            ):
                continue

            if csv_path.name in existing_names:
                print(f"SKIP (already imported): {csv_path.name}")
                skipped += 1
                continue

            dataset, report = await process_upload(
                file_bytes=csv_path.read_bytes(),
                filename=csv_path.name,
                user_id=user.id,
                db=db,
            )
            imported += 1
            print(
                f"OK   {csv_path.name:<26} tf={dataset.timeframe:<4} "
                f"rows={dataset.row_count:>6} status={report['status']}"
            )

    await engine.dispose()
    print(f"\nImported {imported} dataset(s) for {email} ({skipped} already present).")
    return imported


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--email", required=True, help="Target QuantLab user email")
    ap.add_argument(
        "--dir",
        type=Path,
        default=None,
        help="Folder containing .csv market data files (defaults to <repo>/data/market_data)",
    )
    ap.add_argument(
        "--include-raw-1d",
        action="store_true",
        help="Also import raw *_1d.csv files alongside *_1d_repaired.csv",
    )
    args = ap.parse_args()
    target_dir = args.dir or (Path(__file__).resolve().parent.parent.parent / "data" / "market_data")
    asyncio.run(run_import(args.email, target_dir.resolve(), args.include_raw_1d))


if __name__ == "__main__":
    main()
