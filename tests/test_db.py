import asyncio

from sqlalchemy import select
from sqlalchemy.orm import Mapped

from pyms_fastapi.db import Base, BaseModel, Database


class Item(BaseModel):
    __tablename__ = "items"
    name: Mapped[str]


async def _scenario(url: str) -> None:
    database = Database(url)
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async for session in database.session():
        keep, gone = Item(name="keep"), Item(name="gone")
        session.add_all([keep, gone])
        await session.commit()
        gone.soft_delete()
        await session.commit()
        assert (await session.scalars(select(Item.name))).all() == ["keep"]
        everything = await session.scalars(select(Item).execution_options(include_deleted=True))
        assert len(everything.all()) == 2
        await session.delete(gone)
        await session.commit()
        everything = await session.scalars(select(Item).execution_options(include_deleted=True))
        assert len(everything.all()) == 1
    await database.ping()
    await database.dispose()


def test_soft_delete_and_physical_delete(tmp_path) -> None:
    asyncio.run(_scenario(f"sqlite+aiosqlite:///{tmp_path}/test.db"))
