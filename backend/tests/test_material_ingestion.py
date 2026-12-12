import asyncio

import pytest

from app.courses.ingestion import MaterialIngestion


def test_ingestion_rejects_documents_without_extractable_text():
    with pytest.raises(ValueError, match="No extractable text"):
        asyncio.run(MaterialIngestion().ingest_bytes(
            "course-id",
            "document-id",
            b"  \n  ",
            ".txt",
        ))
