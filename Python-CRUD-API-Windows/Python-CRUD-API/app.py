"""A local inventory REST API using FastAPI and SQLite."""
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
import sqlite3

from fastapi import FastAPI, HTTPException, Query, Response, status
from pydantic import BaseModel, Field

DEFAULT_DB = Path(__file__).resolve().parent / "inventory.db"


class ItemInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)
    price: float = Field(ge=0, allow_inf_nan=False)
    quantity: int = Field(ge=0)


class Item(ItemInput):
    id: int


def create_app(db_path: str | Path = DEFAULT_DB) -> FastAPI:
    @contextmanager
    def database():
        connection = sqlite3.connect(str(db_path))
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        with database() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    price REAL NOT NULL,
                    quantity INTEGER NOT NULL
                )
            """)
        yield

    api = FastAPI(title="Inventory CRUD API", version="1.0.0", lifespan=lifespan)

    @api.get("/", tags=["General"])
    def home():
        return {"message": "Inventory API is running", "docs": "/docs"}

    @api.post("/items", response_model=Item, status_code=status.HTTP_201_CREATED, tags=["Items"])
    def create_item(item: ItemInput):
        with database() as db:
            cursor = db.execute(
                "INSERT INTO items (name, description, price, quantity) VALUES (?, ?, ?, ?)",
                (item.name, item.description, item.price, item.quantity),
            )
            row = db.execute("SELECT * FROM items WHERE id = ?", (cursor.lastrowid,)).fetchone()
            return dict(row)

    @api.get("/items", response_model=list[Item], tags=["Items"])
    def list_items(offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=1000)):
        with database() as db:
            rows = db.execute("SELECT * FROM items ORDER BY id LIMIT ? OFFSET ?", (limit, offset)).fetchall()
            return [dict(row) for row in rows]

    @api.get("/items/{item_id}", response_model=Item, tags=["Items"])
    def get_item(item_id: int):
        with database() as db:
            row = db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Item not found")
            return dict(row)

    @api.put("/items/{item_id}", response_model=Item, tags=["Items"])
    def update_item(item_id: int, item: ItemInput):
        with database() as db:
            cursor = db.execute(
                "UPDATE items SET name = ?, description = ?, price = ?, quantity = ? WHERE id = ?",
                (item.name, item.description, item.price, item.quantity, item_id),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Item not found")
            return dict(db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone())

    @api.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Items"])
    def delete_item(item_id: int):
        with database() as db:
            cursor = db.execute("DELETE FROM items WHERE id = ?", (item_id,))
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Item not found")
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return api


app = create_app()
