"""Per-programme collector orchestrating zip download, extraction, and GCS upload.

Downloads each programme's zip archive, extracts all CSV files, uploads
each to GCS under ``raw/{snapshot_date}/{programme}/``, and writes a
manifest recording what was fetched.

State is GCS itself.  If a manifest exists for a snapshot_date, that
programme is skipped (idempotent).  The collector versions all data —
every CSV from every programme for every framework is stored, not just
Norwegian rows.  Filtering is the parser's job.
"""

import hashlib
import io
import json
import zipfile
from datetime import datetime, timezone

from client import CordisClient, PROGRAMMES


def collect_programme(client, store, programme, snapshot_date):
    """Download and store one programme's bulk CSV data.

    Args:
        client: :class:`~client.CordisClient` instance.
        store: :class:`~storage.GCSStore` instance.
        programme: Programme code string.
        snapshot_date: ``yyyy-mm-dd`` string.

    Returns:
        Dict with ``programme``, ``status``, ``files`` list, ``zip_sha256``.
    """
    zip_bytes, sha, url = client.download_zip(programme)

    if zip_bytes is None:
        print(f"  {programme}: 404 (not available)", flush=True)
        return {"programme": programme, "status": "not_found", "files": [], "zip_sha256": None, "url": url}

    zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    files = []

    for name in zf.namelist():
        if name.endswith(".csv"):
            content = zf.read(name)
            csv_sha = hashlib.sha256(content).hexdigest()
            lines = content.count(b"\n")
            path = store.upload_csv(snapshot_date, programme, name, content)
            files.append({
                "filename": name,
                "gcs_path": path,
                "sha256": csv_sha,
                "rows_approx": lines,
                "size_bytes": len(content),
            })
            print(f"  {programme}/{name}: {lines:,} lines, {len(content):,} bytes", flush=True)

    return {
        "programme": programme,
        "status": "ok",
        "files": files,
        "zip_sha256": sha,
        "zip_size_bytes": len(zip_bytes),
        "url": url,
    }


def collect_all(client, store, snapshot_date, programmes=None):
    """Download all programmes for one snapshot date.

    Args:
        client: :class:`~client.CordisClient` instance.
        store: :class:`~storage.GCSStore` instance.
        snapshot_date: ``yyyy-mm-dd`` string.
        programmes: List of programme codes.  Default: all 6.

    Returns:
        Dict with ``snapshot_date``, ``programmes`` list, ``fetched_at_utc``.
    """
    if programmes is None:
        programmes = PROGRAMMES

    if store.manifest_exists(snapshot_date):
        existing = store.load_manifest(snapshot_date)
        print(f"  Manifest exists for {snapshot_date}, skipping ({len(existing.get('programmes', []))} programmes)", flush=True)
        return existing

    fetched_at = datetime.now(timezone.utc).isoformat()
    results = []

    for prog in programmes:
        result = collect_programme(client, store, prog, snapshot_date)
        results.append(result)

    manifest = {
        "snapshot_date": snapshot_date,
        "fetched_at_utc": fetched_at,
        "programmes": results,
    }

    store.upload_manifest(snapshot_date, manifest)
    print(f"  Manifest written for {snapshot_date}", flush=True)

    total_files = sum(len(r["files"]) for r in results)
    total_bytes = sum(r.get("zip_size_bytes", 0) or 0 for r in results)
    print(f"  Total: {total_files} CSV files, {total_bytes:,} bytes downloaded", flush=True)

    return manifest
