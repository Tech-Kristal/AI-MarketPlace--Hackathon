from database.db import connect, migrate
from database.repository import Repository
from models.product import Product


def test_migrate_is_idempotent(tmp_path):
    db_path = tmp_path / "m.db"
    conn = connect(db_path)
    migrate(conn)
    migrate(conn)
    repo = Repository(conn)
    assert repo.next_product_id() == "P001"
    conn.close()


def test_product_images_persist_and_delete(tmp_path):
    db_path = tmp_path / "p.db"
    conn = connect(db_path)
    repo = Repository(conn)
    prod = Product(
        product_id="P001",
        name="Desk Lamp",
        category="Home",
        price=45.0,
        warranty="2 years",
        image_paths=["product_images/P001/abc.png"],
        field_sources={"name": "manual", "warranty": "manual"},
    )
    repo.upsert_product(prod)
    conn.close()

    # Reopen database to verify persistence
    conn2 = connect(db_path)
    repo2 = Repository(conn2)
    loaded = repo2.get_product("P001")
    assert loaded is not None
    assert loaded.image_paths == ["product_images/P001/abc.png"]
    assert loaded.warranty == "2 years"
    assert repo2.next_product_id() == "P002"
    assert len(repo2.get_product_images("P001")) == 1
    assert repo2.delete_product("P001") is True
    assert repo2.get_product("P001") is None
    assert repo2.get_product_images("P001") == []
    conn2.close()
