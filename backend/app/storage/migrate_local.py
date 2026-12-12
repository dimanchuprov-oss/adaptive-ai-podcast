import asyncio
from pathlib import Path

from sqlalchemy import select

from app.core.config import settings
from app.db.models import DocumentRow
from app.db.session import session_factory
from app.storage.object_store import object_storage


async def migrate_local_documents() -> int:
    async with session_factory() as db:
        result = await db.execute(select(DocumentRow).order_by(DocumentRow.id))
        documents = result.scalars().all()

    migrated = 0
    for document in documents:
        if document.storage_path.startswith("courses/"):
            continue

        source = Path(document.storage_path)
        if not source.is_file():
            raise FileNotFoundError(
                f"Local material for document {document.id} was not found: {source}"
            )

        suffix = Path(document.filename).suffix.lower()
        key = f"courses/{document.course_id}/documents/{document.id}{suffix}"
        await object_storage.upload(
            key,
            source.read_bytes(),
            document.content_type or "application/octet-stream",
        )

        async with session_factory() as db:
            row = await db.get(DocumentRow, document.id)
            if row is None:
                raise RuntimeError(f"Document {document.id} disappeared during migration")
            row.storage_path = key
            await db.commit()
        migrated += 1
        print(f"Migrated {document.filename} -> s3://{settings.s3_bucket}/{key}")

    return migrated


async def main() -> None:
    await object_storage.ensure_bucket()
    count = await migrate_local_documents()
    print(f"Migration complete: {count} document(s) moved to S3.")


if __name__ == "__main__":
    asyncio.run(main())
