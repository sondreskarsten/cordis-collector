"""GCS storage operations for the CORDIS collector.

Manages GCS path hierarchy::

    gs://{bucket}/{prefix}/
    ├── raw/{snapshot_date}/{programme}/
    │   ├── organization.csv
    │   ├── project.csv
    │   ├── euroSciVoc.csv
    │   ├── legalBasis.csv
    │   ├── topics.csv
    │   ├── webLink.csv
    │   ├── projectDeliverables.csv
    │   ├── projectPublications.csv
    │   └── reportSummaries.csv
    └── raw/{snapshot_date}/manifest.json

All writes are atomic.  Raw CSVs are write-once per snapshot_date.
"""

import json

from google.cloud import storage as gcs_lib


class GCSStore:
    """GCS client for the CORDIS collector.

    Args:
        bucket_name: GCS bucket name.
        prefix: Path prefix within the bucket.  Default ``"cordis"``.
    """

    def __init__(self, bucket_name, prefix="cordis"):
        self._client = gcs_lib.Client()
        self.bucket = self._client.bucket(bucket_name)
        self.prefix = prefix.rstrip("/")

    def raw_path(self, snapshot_date, programme, filename):
        return f"{self.prefix}/raw/{snapshot_date}/{programme}/{filename}"

    def manifest_path(self, snapshot_date):
        return f"{self.prefix}/raw/{snapshot_date}/manifest.json"

    def upload_csv(self, snapshot_date, programme, filename, content):
        """Upload an extracted CSV file to GCS.

        Args:
            snapshot_date: ``yyyy-mm-dd`` string.
            programme: Programme code (e.g., ``"HORIZON"``).
            filename: CSV filename (e.g., ``"organization.csv"``).
            content: File content as bytes.

        Returns:
            GCS blob path.
        """
        path = self.raw_path(snapshot_date, programme, filename)
        blob = self.bucket.blob(path)
        blob.upload_from_string(content, content_type="text/csv")
        return path

    def upload_manifest(self, snapshot_date, manifest_dict):
        """Upload a snapshot manifest to GCS.

        Args:
            snapshot_date: ``yyyy-mm-dd`` string.
            manifest_dict: Dict with snapshot metadata.
        """
        path = self.manifest_path(snapshot_date)
        blob = self.bucket.blob(path)
        blob.upload_from_string(
            json.dumps(manifest_dict, indent=2, ensure_ascii=False),
            content_type="application/json",
        )

    def manifest_exists(self, snapshot_date):
        """Check if a manifest exists for a given snapshot date."""
        blob = self.bucket.blob(self.manifest_path(snapshot_date))
        return blob.exists()

    def load_manifest(self, snapshot_date):
        """Load and parse a manifest."""
        blob = self.bucket.blob(self.manifest_path(snapshot_date))
        if not blob.exists():
            return None
        return json.loads(blob.download_as_text())

    def list_snapshot_dates(self):
        """List all snapshot dates that have raw data."""
        prefix = f"{self.prefix}/raw/"
        dates = set()
        iterator = self.bucket.list_blobs(prefix=prefix, delimiter="/")
        for page in iterator.pages:
            for p in page.prefixes:
                date_part = p.rstrip("/").split("/")[-1]
                if len(date_part) == 10:
                    dates.add(date_part)
        return sorted(dates)

    def list_programme_csvs(self, snapshot_date, programme):
        """List CSV filenames for a programme in a snapshot."""
        prefix = self.raw_path(snapshot_date, programme, "")
        files = []
        for blob in self.bucket.list_blobs(prefix=prefix):
            filename = blob.name.split("/")[-1]
            if filename.endswith(".csv"):
                files.append(filename)
        return files
