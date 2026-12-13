from __future__ import annotations

from typing import Any

import boto3
from botocore.client import BaseClient
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from starlette.concurrency import run_in_threadpool

from app.core.config import settings


class ObjectStorageError(RuntimeError):
    pass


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


object_storage = S3ObjectStorage()
