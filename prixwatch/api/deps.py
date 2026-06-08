from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from prixwatch.core.database import get_db

# Convenience type alias — use as: `async def route(db: Db)`
Db = Annotated[AsyncSession, Depends(get_db)]
