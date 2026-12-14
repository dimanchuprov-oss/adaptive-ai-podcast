import asyncio

import boto3
import pytest
from botocore.stub import Stubber

from app.core.config import settings
from app.storage.object_store import (
    LocalObjectStorage,
    ObjectStorageError,
    S3ObjectStorage,
    create_object_storage,
)


def test_local_object_storage_round_trips_bytes_and_deletes(tmp_path):
    storage = LocalObjectStorage(tmp_path)
    key = "courses/course-id/documents/document-id.docx"
    content = b"course material"

    asyncio.run(storage.upload(key, content, "application/vnd.openxmlformats"))

    assert (tmp_path / key).read_bytes() == content
    assert asyncio.run(storage.download(key)) == content
    asyncio.run(storage.delete(key))
    assert not (tmp_path / key).exists()


@pytest.mark.parametrize("key", ["../outside.txt", "/outside.txt", r"..\\outside.txt"])
def test_local_object_storage_rejects_paths_outside_root(tmp_path, key):
    storage = LocalObjectStorage(tmp_path)

    with pytest.raises(ObjectStorageError, match="Invalid local storage object key"):
        asyncio.run(storage.upload(key, b"unsafe", "text/plain"))


def test_local_storage_is_the_default_backend(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "storage_backend", "local")
    monkeypatch.setattr(settings, "local_storage_dir", str(tmp_path))

    storage = create_object_storage()

    assert isinstance(storage, LocalObjectStorage)


def create_client():
    return boto3.client(
        "s3",
        endpoint_url="http://localhost:9000",
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )


def test_ensure_bucket_creates_missing_bucket(monkeypatch):
    monkeypatch.setattr(settings, "s3_bucket", "course-materials")
    client = create_client()

    with Stubber(client) as stubber:
        stubber.add_client_error(
            "head_bucket",
            service_error_code="404",
            http_status_code=404,
            expected_params={"Bucket": "course-materials"},
        )
        stubber.add_response(
            "create_bucket",
            {"ResponseMetadata": {"HTTPStatusCode": 200}},
            {"Bucket": "course-materials"},
        )
        asyncio.run(S3ObjectStorage(client).ensure_bucket())

        stubber.assert_no_pending_responses()


def test_upload_writes_bytes_and_content_type(monkeypatch):
    monkeypatch.setattr(settings, "s3_bucket", "course-materials")
    client = create_client()
    content = b"course material"

    with Stubber(client) as stubber:
        stubber.add_response(
            "head_bucket",
            {"ResponseMetadata": {"HTTPStatusCode": 200}},
            {"Bucket": "course-materials"},
        )
        stubber.add_response(
            "put_object",
            {"ETag": '"etag"', "ResponseMetadata": {"HTTPStatusCode": 200}},
            {
                "Bucket": "course-materials",
                "Key": "courses/course-id/documents/document-id.txt",
                "Body": content,
                "ContentLength": len(content),
                "ContentType": "text/plain",
            },
        )
        asyncio.run(S3ObjectStorage(client).upload(
            "courses/course-id/documents/document-id.txt",
            content,
            "text/plain",
        ))

        stubber.assert_no_pending_responses()


def test_yandex_object_storage_omits_location_constraint_on_create_bucket(monkeypatch):
    monkeypatch.setattr(settings, "s3_endpoint", "https://storage.yandexcloud.net")
    monkeypatch.setattr(settings, "s3_bucket", "adaptive-podcast-test")
    monkeypatch.setattr(settings, "s3_region", "ru-central1")
    client = create_client()

    with Stubber(client) as stubber:
        stubber.add_client_error(
            "head_bucket",
            service_error_code="404",
            http_status_code=404,
            expected_params={"Bucket": "adaptive-podcast-test"},
        )
        stubber.add_response(
            "create_bucket",
            {"ResponseMetadata": {"HTTPStatusCode": 200}},
            {"Bucket": "adaptive-podcast-test"},
        )
        asyncio.run(S3ObjectStorage(client).ensure_bucket())

        stubber.assert_no_pending_responses()


def test_default_s3_client_uses_when_required_checksum_policy(monkeypatch):
    monkeypatch.setattr(settings, "s3_endpoint", "https://storage.yandexcloud.net/")
    monkeypatch.setattr(settings, "s3_region", "ru-central1")
    monkeypatch.setattr(settings, "s3_access_key", "key-id")
    monkeypatch.setattr(settings, "s3_secret_key", "secret")

    storage = S3ObjectStorage()

    assert storage._client.meta.endpoint_url == "https://storage.yandexcloud.net"
    assert storage._client.meta.region_name == "ru-central1"
    assert storage._client.meta.config.request_checksum_calculation == "when_required"
    assert storage._client.meta.config.response_checksum_validation == "when_required"
