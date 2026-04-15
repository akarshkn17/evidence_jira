from pathlib import Path

from google.cloud import storage


class GcsArtifactUploader:
    def __init__(self, bucket_name: str, project_id: str | None = None):
        self.bucket_name = bucket_name
        self.project_id = project_id

    def upload_directory(self, source_dir: Path, prefix: str) -> list[str]:
        client = storage.Client(project=self.project_id or None)
        bucket = client.bucket(self.bucket_name)
        uploaded_paths: list[str] = []
        for file_path in sorted(source_dir.rglob("*")):
            if not file_path.is_file():
                continue
            relative_path = file_path.relative_to(source_dir).as_posix()
            object_name = f"{prefix.rstrip('/')}/{relative_path}"
            blob = bucket.blob(object_name)
            blob.upload_from_filename(file_path)
            uploaded_paths.append(f"gs://{self.bucket_name}/{object_name}")
        return uploaded_paths
