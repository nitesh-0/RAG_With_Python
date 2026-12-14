DB Migrations & Alembic — Revision Notes 

# DB Migrations & Alembic — Revision Notes 

Oct 24, 2026 · @nitesh fagoon 

## What is a DB migration, and why do we need it? 

Your SQLAlchemy models (Python classes) describe the shape of your tables. The real database (Postgres) already has that shape physically built, with real rows sitting in it. These two things do not update together automatically — changing a model doesn't change the live table. 

A migration is an explicit, ordered, reviewable script that says: "to go from the previous table shape to this new one, run exactly these SQL operations." It is not a snapshot of the final shape — it's a recorded transformation, usually with both a forward step ( `upgrade` ) and a reverse step ( `downgrade` ). 

We can't just run `ALTER TABLE` by hand because of two compounding problems: 

1. **Existing data needs a decision.** Adding a column to a table that already has rows means deciding what those old rows get for that column. A rename looks, to the database, exactly like "delete one column, add an unrelated one" — it can't infer intent. Only a human (or an explicit script) can make that call. 

2. **Multiple copies of the database exist.** Your laptop, a teammate's laptop, CI, staging, production — each is a separate running database, possibly at a different point in history. All of them need to apply the same sequence of changes, in the same order, to end up identical. 

Alembic is the tool that manages this for SQLAlchemy: it generates the scripts, keeps them in a strict order (a chain), and tracks exactly which scripts any given database has already applied. 

## Setup: installing Alembic (with uv) and the folder structure 

```
uv add alembic psycopg2-binary
uv run alembic init alembic
```

This creates: 

Page 1 of 7 

DB Migrations & Alembic — Revision Notes 

```
your_project/
├── models.py
├── alembic.ini
└── alembic/
    ├── env.py
    ├── script.py.mako
    └── versions/        (empty at first)
```

|File|What it's for|
|---|---|
|`alembic.ini`|Config file; holds settings like the DB connection<br>URL (often overridden in<br>`env.py`instead of<br>hardcoded here)|
|`alembic/env.py`|Runs on every<br>`alembic`command; connects<br>Alembic to your real database AND your<br>SQLAlchemy models so it can compare the two|
|`alembic/script.py.mako`|Template that every new migration file is generated<br>from|
|`alembic/versions/`|The actual chain — every individual migration<br>script lives here as its own file|



Inside `env.py` , point `target_metadata` at your models so autogeneration works: 

```
# alembic/env.py (relevant line)
from models import Base
target_metadata = Base.metadata
```

Since you're using uv, every Alembic command below should be run as `uv run alembic ...` so it executes inside the project's managed virtual environment. 

Practical example: product table exists, adding users + a foreign key **Starting point** — `product` already exists in Postgres with real rows: 

Page 2 of 7 

DB Migrations & Alembic — Revision Notes 

```
# models.py
from sqlalchemy import Column, Integer, String, Numeric
from sqlalchemy.orm import declarative_base
Base = declarative_base()
class Product(Base):
    __tablename__ = "product"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    price = Column(Numeric, nullable=False)
```

**Step 1 — baseline migration.** Even though `product` already exists live, Alembic doesn't know that yet (no `versions/` file, no tracking row in Postgres). Generate a baseline: 

```
uv run alembic revision --autogenerate -m "baseline product table"
```

Alembic inspects the real Postgres catalog, compares it to `target_metadata` , and since they already match, produces a `CREATE TABLE product (...)` migration ( `a1b2c3d4` ). Since the table is already physically there, you don't `upgrade` it — you `stamp` it, telling Alembic "mark this database as already at this point, don't re-run the SQL": 

```
uv run alembic stamp a1b2c3d4
```

### **Step 2 — add the new model + foreign key:** 

```
# models.py
from sqlalchemy import Column, Integer, String, Numeric, ForeignKey
from sqlalchemy.orm import declarative_base, relationship
Base = declarative_base()
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String, nullable=False, unique=True)
    products = relationship("Product", back_populates="owner")
```

Page 3 of 7 

DB Migrations & Alembic — Revision Notes 

```
class Product(Base):
    __tablename__ = "product"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    price = Column(Numeric, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    owner = relationship("User", back_populates="products")
```

`user_id` is deliberately `nullable=True` — existing products have no owner yet, and the database cannot invent one, so this is a human decision written into the model. 

### **Step 3 — generate the migration:** 

```
uv run alembic revision --autogenerate -m "add users table and product fk"
```

This produces `e5f6g7h8` , with `down_revision = "a1b2c3d4"` — the literal chain link to the previous migration: 

```
# alembic/versions/e5f6g7h8_add_users_table_and_product_fk.py
revision = "e5f6g7h8"
down_revision = "a1b2c3d4"
from alembic import op
import sqlalchemy as sa
def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String, nullable=False, unique=True),
    )
    op.add_column(
        "product",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"),
nullable=True)
    )
def downgrade():
    op.drop_column("product", "user_id")
    op.drop_table("users")
```

Page 4 of 7 

DB Migrations & Alembic — Revision Notes 

### **Step 4 — apply it:** 

```
uv run alembic upgrade head
```

Alembic checks the `alembic_version` table in Postgres (currently `a1b2c3d4` ), walks forward to `e5f6g7h8` , runs its `upgrade()` — actually executing `CREATE TABLE users` and `ALTER TABLE product ADD COLUMN user_id` — then updates `alembic_version` to `e5f6g7h8` . 

## Commands reference 

|Command|When to run it|What it does|
|---|---|---|
|`uv add alembic`|Once, at project setup|Adds Alembic as a project<br>dependency|
|`uv run alembic init`<br>`alembic`|Once, at project setup|Creates the<br>`alembic/`<br>folder structure and<br>`alembic.ini`|
|`uv run alembic revision`<br>`--autogenerate -m`<br>`"message"`|Every time you change a<br>model|Compares live DB structure<br>to your SQLAlchemy models<br>and drafts a migration script<br>with the diff (you then<br>review/edit it)|
|`uv run alembic revision`<br>`-m "message"`|When you need a migration<br>with no autogenerated diff<br>(e.g. a pure data-fix<br>migration)|Creates an empty migration<br>file for you to write by hand|
|`uv run alembic upgrade`<br>`head`|After generating a migration,<br>to apply it|Runs every unapplied<br>migration in order, from<br>where this DB currently is<br>up to the latest one|
|`uv run alembic upgrade`<br>`+1`|To apply just the next<br>migration|Moves the DB forward by<br>exactly one step in the chain|
|`uv run alembic downgrade`<br>`-1`|To undo the last applied<br>migration|Runs that migration's<br>`downgrade()`, reversing it|



Page 5 of 7 

DB Migrations & Alembic — Revision Notes 

|Command|When to run it|What it does|
|---|---|---|
|`uv run alembic stamp`<br>`<revision>`|When the DB's real structure<br>already matches a migration<br>(e.g. first-time tracking of an<br>existing table)|Marks the DB as being at<br>that point in the chain<br>WITHOUT running any SQL|
|`uv run alembic current`|Anytime, to check status|Shows which migration this<br>specific database is<br>currently at|
|`uv run alembic history`|Anytime|Lists the full chain of<br>migrations in order|



## How the two challenges are actually solved 

**Existing data / structural decisions.** `user_id` was written as `nullable=True` on purpose. If it had been `nullable=False` with no default, the generated `ALTER TABLE` would fail instantly — Postgres can't invent a value for every existing row. To make it mandatory later, you don't just flip the flag; you write extra steps into the migration by hand: add the column nullable first, run an `UPDATE` to backfill existing rows (e.g. point them at a default "unassigned" user), then a separate `ALTER COLUMN ... SET NOT NULL` . Autogenerate can't write this backfill step — it has no idea what you want old rows to become, so the migration file is where that human decision gets written down explicitly. 

**Multiple environments.** Every database — your laptop, a teammate's laptop, CI, staging, production — keeps its own `alembic_version` row, marking exactly where it is in the chain. When anyone runs `alembic upgrade head` , Alembic reads that database's own marker, then applies only the migrations after that point, in order, until it's caught up. A teammate on an older state and a year-old production database both end up structurally identical after running the same command — because the chain of files is the single shared source of truth, and each database just needs to know where it currently sits in it. 

## Key things to remember 

- A migration is a recorded transformation ("old shape → new shape"), not a snapshot of the final schema. 

- Migrations are ordered and chained: each file's `down_revision` points to the one before it; they can't be shuffled or skipped. 

Page 6 of 7 

DB Migrations & Alembic — Revision Notes 

- `alembic_version` is a single row inside each database, marking exactly which 

- migration that specific database has last applied. 

- `revision --autogenerate` only diffs structure — it never knows what to do with 

- existing data; that always needs explicit code or explicit human review. 

- `stamp` vs `upgrade` : `stamp` marks a migration as applied without running its SQL (used 

- when the real DB already matches, e.g. an existing table being tracked for the first time); `upgrade` actually executes the SQL. 

- Always review autogenerated migration files before running them — autogenerate can miss things (e.g. some constraint types, renames being read as drop+add) or need a manual backfill step added. 

- Commit migration files to version control, exactly like code — they are the shared source of truth every environment relies on. 

- With uv, prefix every Alembic command with `uv run` so it executes inside the project's managed environment. 

Page 7 of 7 

