# Database Documentation

## Database layer
- `database/db.py` contains database initialization/connection setup.
- `database/repository.py` contains repository/data-access operations.
- `models/` contains structured application data models.
- The project tree includes `data/synthetic_market.db`.

The project uses local SQLite-style persistence. The initialization code is the authoritative schema definition.

## Schema reference
Do not guess table names, columns, keys or relationships. Fill in this section directly from the current SQL initialization code.

| Table | Purpose | Primary key | Relationships |
|---|---|---|---|
| `<actual_table_name>` | `<purpose>` | `<actual_key>` | `<actual_foreign_keys>` |

| Column | SQL type | Constraints | Description |
|---|---|---|---|
| `<actual_column>` | `<actual_type>` | `<actual_constraints>` | `<meaning>` |

## Inspecting a SQLite database
```python
import sqlite3

connection = sqlite3.connect("data/synthetic_market.db")
cursor = connection.cursor()

tables = cursor.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
).fetchall()

for (table_name,) in tables:
    print("\\n" + table_name)
    for column in cursor.execute(
        f'PRAGMA table_info("{table_name}")'
    ).fetchall():
        print(column)

connection.close()
```

A local database file may be out of date; compare it with the schema initialization code.

## Maintenance
- Prefer parameterized SQL.
- Keep database operations in the database/repository layer.
- Back up data before destructive schema changes.
- Add tests for initialization and repository behavior.
- Do not commit credentials or unnecessary personal data.
