from __future__ import annotations

import os
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

import boto3
from botocore.client import BaseClient
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from starlette.concurrency import run_in_threadpool

from app.core.config import settings


class ObjectStorageError(RuntimeError):
    pass


class LocalObjectStorage:
    def __init__(self, root: Path | None = None) -> None:
        configured_root = root or Path(settings.local_storage_dir)
        if not configured_root.is_absolute():
            configured_root = Path(__file__).resolve().parents[2] / configured_root
        self._root = configured_root.resolve()

    def _path_for(self, key: str) -> Path:
        relative_path = PurePosixPath(key)
        if (
            relative_path.is_absolute()
            or not relative_path.parts
            or any(part in {"", ".", ".."} for part in relative_path.parts)
            or "\\" in key
        ):
            raise ObjectStorageError("Invalid local storage object key")

        path = (self._root / Path(*relative_path.parts)).resolve()
        try:
            path.relative_to(self._root)
        except ValueError as exc:
            raise ObjectStorageError("Local storage object path escapes its root") from exc
        return path

    async def ensure_bucket(self) -> None:
        try:
            await run_in_threadpool(self._root.mkdir, parents=True, exist_ok=True)
        except OSError as exc:
            raise ObjectStorageError("Cannot create local course material storage") from exc

    async def upload(self, key: str, content: bytes, content_type: str) -> None:
        del content_type
        path = self._path_for(key)
        try:
            await self.ensure_bucket()
            await run_in_threadpool(self._write_atomically, path, content)
        except OSError as exc:
            raise ObjectStorageError(f"Cannot save local object {key!r}") from exc

    @staticmethod
    def _write_atomically(path: Path, content: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary_file:
                temporary_path = Path(temporary_file.name)
                temporary_file.write(content)
            os.replace(temporary_path, path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    async def download(self, key: str) -> bytes:
        path = self._path_for(key)
        try:
            return await run_in_threadpool(path.read_bytes)
        except OSError as exc:
            raise ObjectStorageError(f"Cannot read local object {key!r}") from exc

    async def delete(self, key: str) -> None:
        path = self._path_for(key)
        try:
            await run_in_threadpool(path.unlink, missing_ok=True)
        except OSError as exc:
            raise ObjectStorageError(f"Cannot delete local object {key!r}") from exc


class S3ObjectStorage:
    def __init__(self, client: BaseClient | None = None) -> None:
        if client is not None:
            self._client = client
            return

        config_kwargs: dict[str, Any] = {
            "signature_version": "s3v4",
            "s3": {"addressing_style": settings.s3_addressing_style},
            "retries": {"mode": "standard", "max_attempts": 5},
            "request_checksum_calculation": "when_required",
            "response_checksum_validation": "when_required",
        }
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint.rstrip("/"),
            region_name=settings.s3_region,
            aws_access_key_id=settings.s3_access_key or None,
            aws_secret_access_key=settings.s3_secret_key or None,
            config=Config(**config_kwargs),
        )

    async def ensure_bucket(self) -> None:
        await run_in_threadpool(self._ensure_bucket)

    def _ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=settings.s3_bucket)
            return
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if code not in {"404", "NoSuchBucket", "NotFound"} and status != 404:
                raise ObjectStorageError(
                    f"Cannot access S3 bucket {settings.s3_bucket!r}: {code or status}"
                ) from exc
        except BotoCoreError as exc:
            raise ObjectStorageError("Cannot connect to S3 object storage") from exc

        try:
            options: dict[str, Any] = {"Bucket": settings.s3_bucket}
            is_yandex = "storage.yandexcloud.net" in settings.s3_endpoint.lower()
            if settings.s3_region != "us-east-1" and not is_yandex:
                options["CreateBucketConfiguration"] = {
                    "LocationConstraint": settings.s3_region,
                }
            self._client.create_bucket(**options)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code != "BucketAlreadyOwnedByYou":
                raise ObjectStorageError(
                    f"Cannot create S3 bucket {settings.s3_bucket!r}: {code}"
                ) from exc
        except BotoCoreError as exc:
            raise ObjectStorageError(
                f"Cannot create S3 bucket {settings.s3_bucket!r}"
            ) from exc

    async def upload(
        self,
        key: str,
        content: bytes,
        content_type: str,
    ) -> None:
        await self.ensure_bucket()
        try:
            await run_in_threadpool(
                self._client.put_object,
                Bucket=settings.s3_bucket,
                Key=key,
                Body=content,
                ContentLength=len(content),
                ContentType=content_type,
            )
        except (BotoCoreError, ClientError) as exc:
            raise ObjectStorageError(f"Cannot upload object {key!r} to S3") from exc

    async def download(self, key: str) -> bytes:
        try:
            response = await run_in_threadpool(
                self._client.get_object,
                Bucket=settings.s3_bucket,
                Key=key,
            )
            return await run_in_threadpool(response["Body"].read)
        except (BotoCoreError, ClientError) as exc:
            raise ObjectStorageError(f"Cannot download object {key!r} from S3") from exc

    async def delete(self, key: str) -> None:
        try:
            await run_in_threadpool(
                self._client.delete_object,
                Bucket=settings.s3_bucket,
                Key=key,
            )
        except (BotoCoreError, ClientError) as exc:
            raise ObjectStorageError(f"Cannot delete object {key!r} from S3") from exc


def create_object_storage() -> LocalObjectStorage | S3ObjectStorage:
    if settings.storage_backend == "local":
        return LocalObjectStorage()
    return S3ObjectStorage()


object_storage = create_object_storage()
