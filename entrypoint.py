"""Pipeline entrypoint for the CORDIS collector.

Downloads bulk CSV zip archives from cordis.europa.eu/data/ for all
framework programmes (Horizon Europe, H2020, FP7, FP6, FP5, FP4),
extracts CSVs, and uploads to GCS as versioned snapshots.

Modes:

* ``daily`` — download all programmes for today's date.  Idempotent:
  if a manifest already exists for today, skips.  CORDIS updates
  monthly, so most daily runs produce no change; the weekly schedule
  is the recommended cadence.
* ``backfill`` — download for a specific date (``SNAPSHOT_DATE``).
* ``check`` — HEAD request only, print last-modified headers.

Environment variables:

======================== ============================================= =================
Variable                 Description                                   Default
======================== ============================================= =================
GCS_BUCKET               GCS bucket for storage                        sondre_brreg_data
GCS_PREFIX               Path prefix within bucket                     cordis
RUN_MODE                 ``daily``, ``backfill``, or ``check``         daily
SNAPSHOT_DATE            Date for backfill mode (yyyy-mm-dd)           today
PROGRAMMES               Comma-separated programme list                all
======================== ============================================= =================
"""

import os
import sys
from datetime import date

from client import CordisClient, PROGRAMMES
from storage import GCSStore
from collector import collect_all

GCS_BUCKET = os.environ.get("GCS_BUCKET", "sondre_brreg_data")
GCS_PREFIX = os.environ.get("GCS_PREFIX", "cordis")
RUN_MODE = os.environ.get("RUN_MODE", "daily")
SNAPSHOT_DATE = os.environ.get("SNAPSHOT_DATE", date.today().isoformat())
PROG_FILTER = os.environ.get("PROGRAMMES", "")


def main():
    print(f"{'='*60}", flush=True)
    print(f"  cordis-collector — mode: {RUN_MODE}", flush=True)
    print(f"  {date.today().isoformat()}", flush=True)
    print(f"  GCS: gs://{GCS_BUCKET}/{GCS_PREFIX}/", flush=True)
    print(f"{'='*60}", flush=True)

    client = CordisClient(delay=1.0)
    store = GCSStore(GCS_BUCKET, GCS_PREFIX)

    programmes = [p.strip() for p in PROG_FILTER.split(",") if p.strip()] if PROG_FILTER else None

    if RUN_MODE == "daily":
        snapshot = date.today().isoformat()
        print(f"  Snapshot date: {snapshot}", flush=True)
        collect_all(client, store, snapshot, programmes)

    elif RUN_MODE == "backfill":
        print(f"  Backfill snapshot: {SNAPSHOT_DATE}", flush=True)
        collect_all(client, store, SNAPSHOT_DATE, programmes)

    elif RUN_MODE == "check":
        print(f"  HEAD check:", flush=True)
        for prog in (programmes or PROGRAMMES):
            info = client.head_zip(prog)
            print(f"    {prog}: {info['status']} last_modified={info['last_modified']} size={info['content_length']}", flush=True)

    else:
        print(f"  Unknown RUN_MODE: {RUN_MODE}", flush=True)
        sys.exit(1)

    print(f"\n  Requests: {client.request_count}", flush=True)


if __name__ == "__main__":
    main()
