import json
import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = Path(os.environ.get("CIUDAD_DB_PATH", ROOT / "database" / "ciudad-interactiva.sqlite"))
SCHEMA_PATH = ROOT / "database" / "local_schema.sql"
DEMO_OWNER_ID = "demo-owner-local"
DEMO_CATEGORY_IDS = ("comida", "moda", "bienestar", "panaderia")


def _migrate_business_coordinates(connection):
    columns = {
        row["name"]: row
        for row in connection.execute("PRAGMA table_info(businesses)").fetchall()
    }
    if not columns or not columns["latitude"]["notnull"] and not columns["longitude"]["notnull"]:
        return

    table_sql = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'businesses'"
    ).fetchone()["sql"]
    table_sql, table_replacements = re.subn(
        r"(?i)^CREATE TABLE(?: IF NOT EXISTS)?\s+[`\"\[]?businesses[`\"\]]?\s*\(",
        "CREATE TABLE businesses_coordinate_migration (",
        table_sql,
        count=1,
    )
    table_sql, coordinate_replacements = re.subn(
        r"(?i)\b(latitude|longitude)(\s+REAL)\s+NOT\s+NULL\b",
        r"\1\2",
        table_sql,
    )
    if table_replacements != 1 or coordinate_replacements != 2:
        raise RuntimeError("No se pudo preparar la migración de coordenadas de publicaciones.")

    column_names = [row["name"] for row in columns.values()]
    quoted_columns = ", ".join('"{}"'.format(name.replace('"', '""')) for name in column_names)
    indexes = [
        row["sql"]
        for row in connection.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'index' AND tbl_name = 'businesses' AND sql IS NOT NULL"
        ).fetchall()
    ]

    connection.commit()
    connection.execute("PRAGMA foreign_keys = OFF")
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(table_sql)
        connection.execute(
            "INSERT INTO businesses_coordinate_migration ({0}) SELECT {0} FROM businesses".format(
                quoted_columns
            )
        )
        connection.execute("DROP TABLE businesses")
        connection.execute(
            "ALTER TABLE businesses_coordinate_migration RENAME TO businesses"
        )
        for index_sql in indexes:
            connection.execute(index_sql)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.execute("PRAGMA foreign_keys = ON")


def _migrate_pricing_options(connection):
    table_sql = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'pricing_options'"
    ).fetchone()["sql"]
    if "superfeatured_banner_day" in table_sql:
        return

    table_sql, table_replacements = re.subn(
        r"(?i)^CREATE TABLE(?: IF NOT EXISTS)?\s+[`\"\[]?pricing_options[`\"\]]?\s*\(",
        "CREATE TABLE pricing_options_migration (",
        table_sql,
        count=1,
    )
    table_sql, price_type_replacements = re.subn(
        r"(?i)price_type\s+TEXT\s+NOT\s+NULL\s+CHECK\s*\(\s*price_type\s+IN\s*\(\s*'plan'\s*,\s*'featured_monthly'\s*,\s*'featured_event'\s*\)\s*\)",
        "price_type TEXT NOT NULL CHECK (price_type IN ('plan', 'featured_monthly', 'featured_event', 'superfeatured_banner_day'))",
        table_sql,
        count=1,
    )
    if table_replacements != 1 or price_type_replacements != 1:
        raise RuntimeError("No se pudo preparar la migración de precios de banners.")

    connection.commit()
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(table_sql)
        connection.execute(
            """
            INSERT INTO pricing_options_migration
            SELECT id, price_type, plan_id, duration_days, amount_clp,
                   is_active, created_at, updated_at
            FROM pricing_options
            """
        )
        connection.execute("DROP TABLE pricing_options")
        connection.execute(
            "ALTER TABLE pricing_options_migration RENAME TO pricing_options"
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise


@contextmanager
def connect_database():
    connection = sqlite3.connect(DATABASE_PATH)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    with connect_database() as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        _migrate_business_coordinates(connection)
        _migrate_pricing_options(connection)
        user_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(users)").fetchall()
        }
        if "is_active" not in user_columns:
            connection.execute(
                "ALTER TABLE users ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))"
            )
        migrations = {
            "users": {
                "address": "TEXT NOT NULL DEFAULT ''",
            },
            "categories": {
                "show_in_explore": "INTEGER NOT NULL DEFAULT 1 CHECK (show_in_explore IN (0, 1))",
            },
            "plans": {
                "max_businesses": "INTEGER NOT NULL DEFAULT 1 CHECK (max_businesses BETWEEN 1 AND 4)",
            },
            "businesses": {
                "suspension_reason": "TEXT NOT NULL DEFAULT ''",
                "email": "TEXT NOT NULL DEFAULT ''",
                "featured_by_owner": "INTEGER NOT NULL DEFAULT 0 CHECK (featured_by_owner IN (0, 1))",
                "featured_by_admin": "INTEGER NOT NULL DEFAULT 0 CHECK (featured_by_admin IN (0, 1))",
            },
            "client_plan_assignments": {
                "featured_slots": "INTEGER NOT NULL DEFAULT 0 CHECK (featured_slots BETWEEN 0 AND 4)",
                "quoted_plan_amount_clp": "INTEGER NOT NULL DEFAULT 0 CHECK (quoted_plan_amount_clp >= 0)",
                "quoted_featured_unit_price_clp": "INTEGER NOT NULL DEFAULT 0 CHECK (quoted_featured_unit_price_clp >= 0)",
            },
            "client_plan_requests": {
                "quoted_plan_amount_clp": "INTEGER NOT NULL DEFAULT 0 CHECK (quoted_plan_amount_clp >= 0)",
                "quoted_featured_unit_price_clp": "INTEGER NOT NULL DEFAULT 0 CHECK (quoted_featured_unit_price_clp >= 0)",
            },
            "payments": {
                "payment_method": "TEXT NOT NULL DEFAULT 'virtual' CHECK (payment_method IN ('virtual', 'cash'))",
                "featured_slots": "INTEGER NOT NULL DEFAULT 0 CHECK (featured_slots BETWEEN 0 AND 4)",
                "featured_unit_price_clp": "INTEGER NOT NULL DEFAULT 0 CHECK (featured_unit_price_clp >= 0)",
                "featured_event_id": "TEXT REFERENCES featured_events(id) ON DELETE SET NULL",
                "featured_publication_request_id": "TEXT REFERENCES featured_publication_requests(id) ON DELETE SET NULL",
                "superfeatured_banner_id": "TEXT REFERENCES superfeatured_banners(id) ON DELETE SET NULL",
            },
            "event_flash_posts": {
                "owner_id": "TEXT REFERENCES users(id) ON DELETE SET NULL",
            },
            "motion_media": {
                "target_url": "TEXT NOT NULL DEFAULT ''",
            },
            "superfeatured_banners": {
                "content_mode": "TEXT NOT NULL DEFAULT 'admin' CHECK (content_mode IN ('admin', 'customer'))",
            },
        }
        added_columns = set()
        for table, columns in migrations.items():
            existing_columns = {
                row["name"] for row in connection.execute(
                    "PRAGMA table_info({})".format(table)
                ).fetchall()
            }
            for name, definition in columns.items():
                if name not in existing_columns:
                    connection.execute(
                        "ALTER TABLE {} ADD COLUMN {} {}".format(table, name, definition)
                    )
                    added_columns.add((table, name))

        connection.execute(
            """
            INSERT OR IGNORE INTO user_roles (user_id, role)
            SELECT user_roles.user_id, 'publisher'
            FROM user_roles
            WHERE user_roles.role = 'admin'
            """
        )
        connection.execute(
            """
            INSERT OR IGNORE INTO user_roles (user_id, role)
            SELECT DISTINCT businesses.owner_id, 'publisher'
            FROM businesses
            WHERE businesses.owner_id IS NOT NULL
            """
        )
        connection.execute(
            """
            INSERT OR IGNORE INTO user_roles (user_id, role)
            SELECT DISTINCT event_flash_posts.owner_id, 'publisher'
            FROM event_flash_posts
            WHERE event_flash_posts.owner_id IS NOT NULL
            """
        )
        admin_owner = connection.execute(
            """
            SELECT users.id
            FROM users
            JOIN user_roles ON user_roles.user_id = users.id
            WHERE user_roles.role = 'admin' AND users.is_active = 1
            ORDER BY users.created_at, users.id
            LIMIT 1
            """
        ).fetchone()
        if admin_owner:
            connection.execute(
                "UPDATE businesses SET owner_id = ? WHERE owner_id IS NULL",
                (admin_owner["id"],),
            )
            connection.execute(
                "UPDATE event_flash_posts SET owner_id = ? WHERE owner_id IS NULL",
                (admin_owner["id"],),
            )
        connection.executescript(
            """
            CREATE TRIGGER IF NOT EXISTS businesses_owner_required_insert
            BEFORE INSERT ON businesses
            WHEN NEW.owner_id IS NULL
              OR NOT EXISTS (
                SELECT 1 FROM user_roles
                WHERE user_id = NEW.owner_id AND role = 'publisher'
              )
            BEGIN
              SELECT RAISE(ABORT, 'Cada publicación debe tener un cliente propietario.');
            END;
            CREATE TRIGGER IF NOT EXISTS businesses_owner_required_update
            BEFORE UPDATE OF owner_id ON businesses
            WHEN NEW.owner_id IS NULL
              OR NOT EXISTS (
                SELECT 1 FROM user_roles
                WHERE user_id = NEW.owner_id AND role = 'publisher'
              )
            BEGIN
              SELECT RAISE(ABORT, 'Cada publicación debe tener un cliente propietario.');
            END;
            CREATE TRIGGER IF NOT EXISTS event_flash_owner_required_insert
            BEFORE INSERT ON event_flash_posts
            WHEN NEW.owner_id IS NULL
              OR NOT EXISTS (
                SELECT 1 FROM user_roles
                WHERE user_id = NEW.owner_id AND role = 'publisher'
              )
            BEGIN
              SELECT RAISE(ABORT, 'Cada evento destacado debe tener un cliente propietario.');
            END;
            CREATE TRIGGER IF NOT EXISTS event_flash_owner_required_update
            BEFORE UPDATE OF owner_id ON event_flash_posts
            WHEN NEW.owner_id IS NULL
              OR NOT EXISTS (
                SELECT 1 FROM user_roles
                WHERE user_id = NEW.owner_id AND role = 'publisher'
              )
            BEGIN
              SELECT RAISE(ABORT, 'Cada evento destacado debe tener un cliente propietario.');
            END;
            """
        )

        connection.execute(
            """
            INSERT OR IGNORE INTO categories (
              id, name, eyebrow, image_url, is_active, show_in_explore, sort_order
            )
            VALUES ('eventos', 'Eventos', 'EVENTOS DESTACADOS', '', 1, 0, 1000)
            """
        )

        connection.execute("DELETE FROM businesses WHERE is_demo = 1")
        connection.execute("DELETE FROM user_roles WHERE user_id = ?", (DEMO_OWNER_ID,))
        connection.execute(
            "DELETE FROM users WHERE id = ? AND is_demo = 1",
            (DEMO_OWNER_ID,),
        )
        for category_id in DEMO_CATEGORY_IDS:
            connection.execute(
                """
                DELETE FROM categories
                WHERE id = ?
                  AND NOT EXISTS (
                    SELECT 1 FROM businesses WHERE category_id = ?
                  )
                """,
                (category_id, category_id),
            )

        plans = (
            ("esencial", "1 negocio", "Publica hasta 1 negocio", 10000, 1, '["1 publicación"]', 0),
            ("destacado", "2 negocios", "Publica hasta 2 negocios", 18000, 2, '["2 publicaciones"]', 0),
            ("negocios_3", "3 negocios", "Publica hasta 3 negocios", 28000, 3, '["3 publicaciones"]', 0),
            ("negocios_4", "4 negocios", "Publica hasta 4 negocios", 38000, 4, '["4 publicaciones"]', 0),
        )
        connection.executemany(
            """
            INSERT OR IGNORE INTO plans
              (id, name, description, amount_clp, max_businesses, features_json, is_featured)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            plans,
        )
        connection.executemany(
            """
            UPDATE plans
            SET name = ?, description = ?, max_businesses = ?,
                billing_period = 'month', features_json = ?, is_featured = ?, is_active = 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            [
                (name, description, max_businesses, features, featured, plan_id)
                for plan_id, name, description, amount, max_businesses, features, featured in plans
            ],
        )
        pricing_rows = [
            (
                "plan:{}:30".format(plan_id),
                "plan",
                plan_id,
                30,
                amount,
            )
            for plan_id, _name, _description, amount, _max, _features, _featured in plans
        ]
        pricing_rows.extend([
            ("featured_monthly:30", "featured_monthly", "", 30, 5000),
            ("featured_event:1", "featured_event", "", 1, 0),
            ("featured_event:3", "featured_event", "", 3, 0),
            ("featured_event:5", "featured_event", "", 5, 0),
            ("featured_event:7", "featured_event", "", 7, 0),
            ("featured_event:14", "featured_event", "", 14, 0),
            ("featured_event:30", "featured_event", "", 30, 0),
            ("superfeatured_banner_day:1", "superfeatured_banner_day", "", 1, 1000),
        ])
        connection.executemany(
            """
            INSERT OR IGNORE INTO pricing_options
              (id, price_type, plan_id, duration_days, amount_clp)
            VALUES (?, ?, ?, ?, ?)
            """,
            pricing_rows,
        )
        if ("client_plan_assignments", "quoted_plan_amount_clp") in added_columns:
            connection.execute(
                """
                UPDATE client_plan_assignments
                SET quoted_plan_amount_clp = COALESCE((
                      SELECT amount_clp FROM pricing_options
                      WHERE price_type = 'plan'
                        AND plan_id = client_plan_assignments.plan_id
                        AND duration_days = 30
                    ), 0),
                    quoted_featured_unit_price_clp = COALESCE((
                      SELECT amount_clp FROM pricing_options
                      WHERE price_type = 'featured_monthly'
                        AND duration_days = 30
                    ), 0)
                """
            )
        connection.execute(
            """
            UPDATE plans
            SET is_active = 0, updated_at = CURRENT_TIMESTAMP
            WHERE id NOT IN ('esencial', 'destacado', 'negocios_3', 'negocios_4')
            """
        )

        map_reference = {
            "latitude": -36.14151216020107,
            "longitude": -71.82224037559277,
            "zoom": 17,
            "map_type": "satellite",
        }
        connection.execute(
            """
            INSERT OR IGNORE INTO site_settings (key, value_json)
            VALUES ('map_reference', ?)
            """,
            (json.dumps(map_reference),),
        )

        counts = {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("users", "categories", "businesses", "plans", "site_settings")
        }

    print(f"Base local creada/verificada: {DATABASE_PATH}")
    print("Registros:", ", ".join(f"{table}={count}" for table, count in counts.items()))


if __name__ == "__main__":
    initialize_database()
