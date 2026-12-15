from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings

engine: AsyncEngine = create_async_engine(settings.database_url, future=True)
session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


async def init_db() -> None:
    import asyncio
    import logging

    from sqlalchemy import text

    from app.db.models import Base, CourseRow

    logger = logging.getLogger(__name__)
    for attempt in range(1, 11):
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            break
        except OSError as exc:
            if attempt == 10:
                raise
            logger.warning("Database is not ready yet (attempt %s/10): %s", attempt, exc)
            await asyncio.sleep(1.0)

    async with engine.begin() as connection:
        if settings.database_url.startswith("sqlite"):
            columns = await connection.execute(text("PRAGMA table_info(sessions)"))
            names = {row[1] for row in columns.fetchall()}
            if "turn_count" not in names:
                await connection.execute(text("ALTER TABLE sessions ADD COLUMN turn_count INTEGER NOT NULL DEFAULT 0"))

            columns = await connection.execute(text("PRAGMA table_info(courses)"))
            names = {row[1] for row in columns.fetchall()}
            if "category" not in names:
                await connection.execute(
                    text("ALTER TABLE courses ADD COLUMN category VARCHAR(32) NOT NULL DEFAULT 'Разработка'")
                )
                await connection.execute(
                    text("UPDATE courses SET category = 'Маркетинг' WHERE id = 'demo-course'")
                )
            if "scheduled_date" not in names:
                await connection.execute(
                    text("ALTER TABLE courses ADD COLUMN scheduled_date DATE")
                )

            columns = await connection.execute(text("PRAGMA table_info(chunks)"))
            names = {row[1] for row in columns.fetchall()}
            if "position" not in names:
                await connection.execute(
                    text("ALTER TABLE chunks ADD COLUMN position INTEGER NOT NULL DEFAULT 0")
                )
                await connection.execute(text(
                    "UPDATE chunks SET position = ("
                    "SELECT COUNT(*) - 1 FROM chunks AS previous "
                    "WHERE previous.document_id = chunks.document_id "
                    "AND previous.rowid <= chunks.rowid)"
                ))
        elif settings.database_url.startswith("postgresql"):
            await connection.execute(
                text("ALTER TABLE sessions ADD COLUMN IF NOT EXISTS turn_count INTEGER NOT NULL DEFAULT 0")
            )
            await connection.execute(
                text("ALTER TABLE courses ADD COLUMN IF NOT EXISTS category VARCHAR(32) NOT NULL DEFAULT 'Разработка'")
            )
            await connection.execute(
                text("ALTER TABLE courses ADD COLUMN IF NOT EXISTS scheduled_date DATE")
            )
            await connection.execute(
                text("ALTER TABLE chunks ADD COLUMN IF NOT EXISTS position INTEGER NOT NULL DEFAULT 0")
            )

    async with session_factory() as db:
        existing = await db.get(CourseRow, "demo-course")
        if existing is None:
            db.add(CourseRow(
                id="demo-course",
                title="Цифровой маркетинг",
                description="Демонстрационный интерактивный курс",
                category="Маркетинг",
                status="published",
            ))
            await db.commit()
