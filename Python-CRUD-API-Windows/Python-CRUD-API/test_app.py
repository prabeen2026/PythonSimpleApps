import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from app import create_app


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(Path(self.folder.name) / "test.db"))
        self.client.__enter__()
        self.item = {"name": "Notebook", "description": "A5 notebook", "price": 3.5, "quantity": 10}

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.folder.cleanup()

    def test_crud(self):
        response = self.client.post("/items", json=self.item)
        self.assertEqual(response.status_code, 201)
        item_id = response.json()["id"]
        self.assertEqual(self.client.get("/items").json()[0]["name"], "Notebook")
        self.assertEqual(self.client.get(f"/items/{item_id}").status_code, 200)
        updated = {**self.item, "quantity": 20}
        response = self.client.put(f"/items/{item_id}", json=updated)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["quantity"], 20)
        self.assertEqual(self.client.delete(f"/items/{item_id}").status_code, 204)
        self.assertEqual(self.client.get(f"/items/{item_id}").status_code, 404)
        self.assertEqual(self.client.get("/items").json(), [])

    def test_validation_and_missing_items(self):
        self.assertEqual(self.client.post("/items", json={**self.item, "price": -1}).status_code, 422)
        self.assertEqual(self.client.get("/items/999").status_code, 404)
        self.assertEqual(self.client.put("/items/999", json=self.item).status_code, 404)
        self.assertEqual(self.client.delete("/items/999").status_code, 404)


if __name__ == "__main__":
    unittest.main()
