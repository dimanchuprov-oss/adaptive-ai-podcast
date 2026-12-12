import asyncio

import boto3
from botocore.stub import Stubber

from app.core.config import settings
from app.storage.object_store import S3ObjectStorage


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
