import hashlib
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import BinaryIO

from app.config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class StorageService:
    def __init__(self):
        self._backend = settings.storage_backend

    async def upload(
        self,
        file: BinaryIO,
        filename: str,
        folder: str = "",
        content_type: str | None = None,
    ) -> dict:
        file_id = str(uuid.uuid4())
        timestamp = datetime.now(timezone.utc).strftime("%Y/%m/%d")
        ext = Path(filename).suffix
        safe_name = f"{file_id}{ext}"

        if self._backend == "local":
            return await self._upload_local(file, safe_name, folder, timestamp, content_type)
        elif self._backend == "s3":
            return await self._upload_s3(file, safe_name, folder, timestamp, content_type)
        else:
            raise ValueError(f"Unsupported storage backend: {self._backend}")

    async def _upload_local(
        self,
        file: BinaryIO,
        filename: str,
        folder: str,
        timestamp: str,
        content_type: str | None = None,
    ) -> dict:
        storage_path = Path(settings.storage_local_path) / folder / timestamp
        storage_path.mkdir(parents=True, exist_ok=True)

        file_path = storage_path / filename
        content = file.read()

        file_path.write_bytes(content)

        checksum = hashlib.sha256(content).hexdigest()

        return {
            "id": filename.replace(Path(filename).suffix, ""),
            "filename": filename,
            "path": str(file_path),
            "url": settings.storage_local_url_prefix.format(folder=folder, timestamp=timestamp, filename=filename),
            "size": len(content),
            "content_type": content_type or settings.storage_default_content_type,
            "checksum": checksum,
            "storage_backend": "local",
        }

    async def _upload_s3(
        self,
        file: BinaryIO,
        filename: str,
        folder: str,
        timestamp: str,
        content_type: str | None = None,
    ) -> dict:
        content = file.read()
        checksum = hashlib.sha256(content).hexdigest()
        key = f"{folder}/{timestamp}/{filename}"

        try:
            import boto3
            s3_client = boto3.client(
                "s3",
                region_name=settings.storage_s3_region,
                aws_access_key_id=settings.storage_s3_access_key,
                aws_secret_access_key=settings.storage_s3_secret_key,
            )
            s3_client.put_object(
                Bucket=settings.storage_s3_bucket,
                Key=key,
                Body=content,
                ContentType=content_type or "application/octet-stream",
            )
        except ImportError:
            raise ImportError("boto3 is required for S3 storage")
        except Exception as e:
            logger.error(f"S3 upload failed: {e}")
            raise

        return {
            "id": filename.replace(Path(filename).suffix, ""),
            "filename": filename,
            "path": key,
            "url": f"s3://{settings.storage_s3_bucket}/{key}",
            "size": len(content),
            "content_type": content_type or settings.storage_default_content_type,
            "checksum": checksum,
            "storage_backend": "s3",
        }

    async def delete(self, path: str, backend: str | None = None) -> bool:
        backend = backend or self._backend
        if backend == "local":
            return await self._delete_local(path)
        elif backend == "s3":
            return await self._delete_s3(path)
        return False

    async def _delete_local(self, path: str) -> bool:
        try:
            file_path = Path(path)
            if file_path.exists():
                file_path.unlink()
                return True
            return False
        except Exception as e:
            logger.error(f"Local file delete failed: {e}")
            return False

    async def _delete_s3(self, key: str) -> bool:
        try:
            import boto3
            s3_client = boto3.client("s3", region_name=settings.storage_s3_region)
            s3_client.delete_object(Bucket=settings.storage_s3_bucket, Key=key)
            return True
        except Exception as e:
            logger.error(f"S3 delete failed: {e}")
            return False


storage_service = StorageService()
