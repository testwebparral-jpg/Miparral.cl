import hashlib
import http.cookiejar
import io
import json
import os
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from urllib.parse import parse_qs, urlencode, urlsplit
import urllib.request
from pathlib import Path
from unittest.mock import patch
import uuid

from PIL import Image

import server as local_server
from scripts import init_local_db


class FakeHttpResponse(io.BytesIO):
    def __init__(self, content, url):
        super().__init__(content)
        self.url = url

    def geturl(self):
        return self.url


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


class LocalApiTests(unittest.TestCase):
    def setUp(self):
        local_server._indicator_cache = None
        local_server._indicator_cache_at = 0.0
        local_server._mascot_facts_cache = []
        local_server._mascot_facts_cache_at = 0.0
        local_server._mascot_facts_attempt_at = 0.0
        local_server._mascot_facts_checked_at = ""
        local_server._mascot_facts_index = 0
        local_server._news_cache = []
        local_server._news_cache_at = 0.0
        local_server._news_attempt_at = 0.0
        local_server._news_checked_at = ""
        self.temporary_directory = tempfile.TemporaryDirectory()
        database_path = Path(self.temporary_directory.name) / "test.sqlite"
        init_local_db.DATABASE_PATH = database_path
        local_server.DATABASE_PATH = database_path
        self.original_root = local_server.ROOT
        local_server.ROOT = Path(self.temporary_directory.name)
        init_local_db.initialize_database()
        local_server.create_local_admin(
            "admin@example.test",
            "admin123",
            "Test Admin",
        )
        self.publisher_cookie_jar = http.cookiejar.CookieJar()
        self.publisher_opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.publisher_cookie_jar)
        )
        publisher_id = str(uuid.uuid4())
        with local_server.connect_database() as connection:
            connection.execute(
                """
                INSERT INTO users (id, email, full_name, password_hash)
                VALUES (?, ?, ?, ?)
                """,
                (
                    publisher_id,
                    "publisher@example.test",
                    "Test Publisher",
                    local_server.encode_password("publisher-password-local-123"),
                ),
            )
            connection.execute(
                "INSERT INTO user_roles (user_id, role) VALUES (?, 'publisher')",
                (publisher_id,),
            )
        self.http_server = local_server.ThreadingHTTPServer(
            ("127.0.0.1", 0),
            local_server.PortalHandler,
        )
        self.base_url = "http://127.0.0.1:{}".format(self.http_server.server_port)
        self.server_thread = threading.Thread(target=self.http_server.serve_forever, daemon=True)
        self.server_thread.start()
        self.admin_opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def tearDown(self):
        self.http_server.shutdown()
        self.http_server.server_close()
        self.server_thread.join(timeout=3)
        local_server.ROOT = self.original_root
        self.temporary_directory.cleanup()

    def request(self, path, method="GET", payload=None, opener=None):
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            self.base_url + path,
            data=body,
            method=method,
            headers={"Content-Type": "application/json"} if body else {},
        )
        try:
            response = (opener or urllib.request.build_opener()).open(request)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.code, json.loads(response.read().decode("utf-8"))

    def request_bytes(self, path, body, content_type, opener=None, headers=None):
        request_headers = {"Content-Type": content_type}
        request_headers.update(headers or {})
        request = urllib.request.Request(
            self.base_url + path,
            data=body,
            method="POST",
            headers=request_headers,
        )
        try:
            response = (opener or urllib.request.build_opener()).open(request)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.code, json.loads(response.read().decode("utf-8"))

    def cover_gif(self, width=1200, height=675):
        output = io.BytesIO()
        frames = [
            Image.new("RGB", (width, height), color)
            for color in ("#214c35", "#e7bb55")
        ]
        frames[0].save(
            output,
            format="GIF",
            save_all=True,
            append_images=frames[1:],
            duration=120,
            loop=0,
        )
        return output.getvalue()

    def png_image(self, width=320, height=180, color="#347342"):
        output = io.BytesIO()
        Image.new("RGB", (width, height), color).save(output, format="PNG")
        return output.getvalue()

    def login_admin(self):
        return self.request(
            "/api/session",
            "POST",
            {"email": "admin@example.test", "password": "admin123"},
            self.admin_opener,
        )

    def record_payment(self, client_id, paid_at=None, payment_method="cash"):
        return self.request(
            "/api/admin/clients/{}/payments".format(client_id),
            "POST",
            {
                "paid_at": paid_at or date.today().isoformat(),
                "payment_method": payment_method,
            },
            self.admin_opener,
        )

    def create_story_business(self, owner_email="publisher@example.test", assign_membership=True):
        business_id = str(uuid.uuid4())
        category_id = str(uuid.uuid4())
        with local_server.connect_database() as connection:
            owner = connection.execute("SELECT id FROM users WHERE email = ?", (owner_email,)).fetchone()
            if assign_membership:
                connection.execute(
                    """
                    INSERT INTO client_plan_assignments (id, client_id, plan_id, payment_method)
                    VALUES (?, ?, 'esencial', 'cash')
                    """,
                    (str(uuid.uuid4()), owner["id"]),
                )
                connection.execute(
                    """
                    INSERT INTO payments (
                        id, owner_id, plan_id, amount_clp, status, payment_method, paid_at
                    )
                    VALUES (?, ?, 'esencial', 10000, 'approved', 'cash', ?)
                    """,
                    (str(uuid.uuid4()), owner["id"], date.today().isoformat()),
                )
            connection.execute(
                "INSERT INTO categories (id, name) VALUES (?, ?)",
                (category_id, "Historias"),
            )
            connection.execute(
                """
                INSERT INTO businesses (
                    id, owner_id, category_id, name, slug, latitude, longitude, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'active')
                """,
                (
                    business_id,
                    owner["id"],
                    category_id,
                    "Local de prueba",
                    "local-de-prueba-" + business_id[:8],
                    -36.14,
                    -71.82,
                ),
            )
        return business_id

    def create_uploaded_image_story(self, business_id):
        upload_status, uploaded = self.request_bytes(
            "/api/admin/stories/images",
            self.cover_gif(),
            "image/gif",
            self.admin_opener,
        )
        self.assertEqual(upload_status, 201)
        create_status, created = self.request(
            "/api/admin/stories",
            "POST",
            {"business_id": business_id, "image_url": uploaded["media_url"]},
            self.admin_opener,
        )
        self.assertEqual(create_status, 201)
        media_path = local_server.story_media_path(uploaded["media_url"])
        thumbnail_url = local_server.image_thumbnail_url(uploaded["media_url"])
        thumbnail_path = local_server.ROOT / thumbnail_url.lstrip("/")
        return created["story"]["id"], media_path, thumbnail_path

    def test_database_starts_with_empty_category_and_business_lists(self):
        self.assertEqual(self.login_admin()[0], 200)
        status, data = self.request("/api/portal")
        self.assertEqual(status, 200)
        self.assertEqual(
            [(item["id"], item["showInExplore"]) for item in data["categories"]],
            [("eventos", False)],
        )
        self.assertEqual(data["shops"], [])
        self.assertEqual(
            [(plan["max_businesses"], plan["amount_clp"]) for plan in data["plans"]],
            [(1, 10000), (2, 18000), (3, 28000), (4, 38000)],
        )
        banner_day_price = next(
            price for price in self.request(
                "/api/admin/pricing",
                opener=self.admin_opener,
            )[1]["prices"]
            if price["price_type"] == "superfeatured_banner_day"
        )
        self.assertEqual(banner_day_price["amount_clp"], 1000)

    def test_legacy_pricing_table_migrates_to_accept_banner_daily_price(self):
        database_path = Path(self.temporary_directory.name) / "legacy.sqlite"
        connection = sqlite3.connect(database_path)
        connection.row_factory = sqlite3.Row
        connection.execute(
            """
            CREATE TABLE pricing_options (
              id TEXT PRIMARY KEY,
              price_type TEXT NOT NULL CHECK (price_type IN ('plan', 'featured_monthly', 'featured_event')),
              plan_id TEXT NOT NULL DEFAULT '',
              duration_days INTEGER NOT NULL CHECK (duration_days > 0),
              amount_clp INTEGER NOT NULL CHECK (amount_clp >= 0),
              is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              UNIQUE (price_type, plan_id, duration_days),
              CHECK (
                (price_type = 'plan' AND plan_id != '')
                OR (price_type != 'plan' AND plan_id = '')
              )
            )
            """
        )
        connection.execute(
            """
            INSERT INTO pricing_options (id, price_type, plan_id, duration_days, amount_clp)
            VALUES ('featured_monthly:30', 'featured_monthly', '', 30, 5000)
            """
        )
        init_local_db._migrate_pricing_options(connection)
        connection.execute(
            """
            INSERT INTO pricing_options (id, price_type, plan_id, duration_days, amount_clp)
            VALUES ('superfeatured_banner_day:1', 'superfeatured_banner_day', '', 1, 1000)
            """
        )
        prices = connection.execute(
            "SELECT price_type, amount_clp FROM pricing_options ORDER BY price_type"
        ).fetchall()
        connection.close()
        self.assertEqual(
            [(row["price_type"], row["amount_clp"]) for row in prices],
            [("featured_monthly", 5000), ("superfeatured_banner_day", 1000)],
        )

    def test_motion_media_management_requires_admin_and_valid_youtube_links(self):
        status, _ = self.request("/api/admin/motion-media")
        self.assertEqual(status, 401)
        self.assertEqual(self.login_admin()[0], 200)

        status, data = self.request(
            "/api/admin/motion-media",
            "POST",
            {"youtube_url": "https://example.test/watch?v=AbCdEf12345"},
            self.admin_opener,
        )
        self.assertEqual(status, 400)
        self.assertIn("YouTube", data["error"])

        status, data = self.request(
            "/api/admin/motion-media",
            "POST",
            {"youtube_url": "https://youtu.be/AbCdEf12345", "title": "Parral"},
            self.admin_opener,
        )
        self.assertEqual(status, 201)
        self.assertEqual(data["item"]["type"], "youtube")
        self.assertEqual(data["item"]["url"], "AbCdEf12345")

        status, data = self.request("/api/portal")
        self.assertEqual(status, 200)
        self.assertEqual(data["motionMedia"][0]["title"], "Parral")

        publisher_login_status, _ = self.request(
            "/api/session",
            "POST",
            {"email": "publisher@example.test", "password": "publisher-password-local-123"},
            self.publisher_opener,
        )
        self.assertEqual(publisher_login_status, 200)
        status, _ = self.request("/api/admin/motion-media", opener=self.publisher_opener)
        self.assertEqual(status, 403)

    def test_motion_media_upload_validates_format_and_delete_removes_file(self):
        self.assertEqual(self.login_admin()[0], 200)
        target_url = "https://example.test/parral"
        status, data = self.request_bytes(
            "/api/admin/motion-media/upload",
            self.cover_gif(),
            "image/gif",
            self.admin_opener,
            {
                "X-Media-Target-URL": "https%3A%2F%2Fexample.test%2Fparral",
                "X-Media-Title": "Fiesta%20de%20Parral.gif",
            },
        )
        self.assertEqual(status, 201)
        item = data["item"]
        self.assertEqual(item["type"], "gif")
        self.assertEqual(item["targetUrl"], target_url)
        self.assertEqual(item["title"], "Fiesta de Parral.gif")
        media_path = local_server.ROOT / item["url"].lstrip("/")
        thumbnail_path = local_server.ROOT / item["thumbnailUrl"].lstrip("/")
        self.assertTrue(media_path.is_file())
        self.assertTrue(thumbnail_path.is_file())
        with Image.open(thumbnail_path) as thumbnail:
            self.assertLessEqual(max(thumbnail.size), 480)
        with urllib.request.urlopen(self.base_url + item["url"]) as response:
            self.assertEqual(response.headers.get_content_type(), "image/gif")
            with Image.open(io.BytesIO(response.read())) as uploaded_gif:
                self.assertEqual(uploaded_gif.format, "GIF")
                self.assertEqual(uploaded_gif.n_frames, 2)

        status, data = self.request_bytes(
            "/api/admin/motion-media/upload",
            b"not a gif",
            "image/gif",
            self.admin_opener,
        )
        self.assertEqual(status, 400)
        self.assertIn("formato", data["error"])

        status, _ = self.request(
            "/api/admin/motion-media/" + item["id"],
            "DELETE",
            opener=self.admin_opener,
        )
        self.assertEqual(status, 200)
        self.assertFalse(media_path.exists())
        self.assertFalse(thumbnail_path.exists())

    def test_motion_media_has_a_twenty_item_limit(self):
        self.assertEqual(self.login_admin()[0], 200)
        youtube_item = {"youtube_url": "https://www.youtube.com/watch?v=AbCdEf12345"}
        for _ in range(local_server.MOTION_MEDIA_MAX_ITEMS):
            status, _ = self.request(
                "/api/admin/motion-media",
                "POST",
                youtube_item,
                self.admin_opener,
            )
            self.assertEqual(status, 201)

        status, data = self.request(
            "/api/admin/motion-media",
            "POST",
            youtube_item,
            self.admin_opener,
        )
        self.assertEqual(status, 409)
        self.assertIn("máximo de 20", data["error"])
        status, data = self.request("/api/portal")
        self.assertEqual(status, 200)
        self.assertEqual(len(data["motionMedia"]), 20)
        self.assertEqual(data["mapReference"]["latitude"], -36.14151216020107)

    def test_site_popups_are_admin_only_limited_and_publicly_ordered(self):
        status, _ = self.request("/api/admin/site-popups")
        self.assertEqual(status, 401)
        publisher_login_status, _ = self.request(
            "/api/session",
            "POST",
            {"email": "publisher@example.test", "password": "publisher-password-local-123"},
            self.publisher_opener,
        )
        self.assertEqual(publisher_login_status, 200)
        status, _ = self.request(
            "/api/admin/site-popups",
            opener=self.publisher_opener,
        )
        self.assertEqual(status, 403)
        status, _ = self.request_bytes(
            "/api/admin/site-popups",
            self.png_image(),
            "image/png",
            self.publisher_opener,
        )
        self.assertEqual(status, 403)
        self.assertEqual(self.login_admin()[0], 200)

        uploaded = []
        for index in range(local_server.SITE_POPUP_MAX_ITEMS):
            status, popup = self.request_bytes(
                "/api/admin/site-popups",
                self.png_image(color="#34734{}".format(index)),
                "image/png",
                self.admin_opener,
                {"X-Popup-Title": "Evento {}".format(index + 1)},
            )
            self.assertEqual(status, 201)
            uploaded.append(popup)
            self.assertTrue(
                (local_server.ROOT / popup["image_url"].lstrip("/")).is_file()
            )
            self.assertTrue(
                (local_server.ROOT / popup["thumbnail_url"].lstrip("/")).is_file()
            )
            with urllib.request.urlopen(
                self.base_url + popup["image_url"]
            ) as image_response:
                self.assertEqual(image_response.status, 200)
                self.assertTrue(image_response.headers.get_content_type().startswith("image/"))

        status, error = self.request_bytes(
            "/api/admin/site-popups",
            self.png_image(),
            "image/png",
            self.admin_opener,
        )
        self.assertEqual(status, 409)
        self.assertIn("5 espacios", error["error"])

        status, admin_data = self.request(
            "/api/admin/site-popups",
            opener=self.admin_opener,
        )
        self.assertEqual(status, 200)
        self.assertEqual([item["title"] for item in admin_data["items"]], [
            "Evento 1",
            "Evento 2",
            "Evento 3",
            "Evento 4",
            "Evento 5",
        ])
        status, portal = self.request("/api/portal")
        self.assertEqual(status, 200)
        self.assertEqual(
            [item["id"] for item in portal["sitePopups"]],
            [item["id"] for item in uploaded],
        )
        self.assertEqual(
            self.request(
                "/api/admin/site-popups/" + uploaded[0]["id"],
                "DELETE",
                opener=self.publisher_opener,
            )[0],
            403,
        )
        status, _ = self.request(
            "/api/admin/site-popups/" + uploaded[0]["id"],
            "DELETE",
            opener=self.admin_opener,
        )
        self.assertEqual(status, 200)
        self.assertFalse(
            (local_server.ROOT / uploaded[0]["image_url"].lstrip("/")).exists()
        )
        self.assertFalse(
            (local_server.ROOT / uploaded[0]["thumbnail_url"].lstrip("/")).exists()
        )
        status, _ = self.request_bytes(
            "/api/admin/site-popups",
            self.png_image(),
            "image/png",
            self.admin_opener,
            {"X-Popup-Title": "Reemplazo"},
        )
        self.assertEqual(status, 201)
        with local_server.connect_database() as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM payments").fetchone()[0], 0)

    def test_publisher_can_save_personal_address_in_account(self):
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": "publisher@example.test", "password": "publisher-password-local-123"},
                self.publisher_opener,
            )[0],
            200,
        )
        status, account = self.request("/api/account", opener=self.publisher_opener)
        self.assertEqual(status, 200)
        self.assertEqual(account["client"]["address"], "")

        update_status, updated = self.request(
            "/api/account",
            "PUT",
            {
                "full_name": "Test Publisher",
                "email": "publisher@example.test",
                "phone": "+56912345678",
                "address": "Av. Aníbal Pinto 123, Parral",
            },
            self.publisher_opener,
        )
        self.assertEqual(update_status, 200)
        self.assertEqual(updated["client"]["address"], "Av. Aníbal Pinto 123, Parral")
        _, refreshed_account = self.request("/api/account", opener=self.publisher_opener)
        self.assertEqual(refreshed_account["client"]["address"], "Av. Aníbal Pinto 123, Parral")

        invalid_status, invalid = self.request(
            "/api/account",
            "PUT",
            {
                "full_name": "Test Publisher",
                "email": "publisher@example.test",
                "phone": "",
                "address": "a" * 256,
            },
            self.publisher_opener,
        )
        self.assertEqual(invalid_status, 400)
        self.assertIn("dirección", invalid["error"])

    def test_plan_renewal_opens_one_day_before_expiry_and_stays_open_after_expiry(self):
        self.create_story_business()
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": "publisher@example.test", "password": "publisher-password-local-123"},
                self.publisher_opener,
            )[0],
            200,
        )

        _, account_before_window = self.request("/api/account", opener=self.publisher_opener)
        self.assertFalse(account_before_window["can_request_plan_renewal"])
        early_status, early_response = self.request(
            "/api/account/plan-renewal",
            "POST",
            {"plan_id": "destacado"},
            self.publisher_opener,
        )
        self.assertEqual(early_status, 409)
        self.assertIn("un día antes", early_response["error"])

        def paid_date_for_expiry(expiry_date):
            for days_before in range(1, 35):
                paid_date = expiry_date - timedelta(days=days_before)
                if local_server.add_one_month(paid_date) == expiry_date:
                    return paid_date.isoformat()
            self.fail("No se pudo encontrar una fecha de pago para la vigencia solicitada.")

        tomorrow = date.today() + timedelta(days=1)
        with local_server.connect_database() as connection:
            connection.execute(
                "UPDATE payments SET paid_at = ? WHERE owner_id = ?",
                (
                    paid_date_for_expiry(tomorrow),
                    connection.execute(
                        "SELECT id FROM users WHERE email = ?",
                        ("publisher@example.test",),
                    ).fetchone()["id"],
                ),
            )
        _, account_at_window = self.request("/api/account", opener=self.publisher_opener)
        self.assertTrue(account_at_window["can_request_plan_renewal"])
        eligible_status, renewal = self.request(
            "/api/account/plan-renewal",
            "POST",
            {"plan_id": "destacado", "featured_slots": 2},
            self.publisher_opener,
        )
        self.assertEqual(eligible_status, 201)
        self.assertEqual(renewal["featured_slots"], 2)
        self.assertEqual(
            renewal["total_amount_clp"],
            renewal["amount_clp"] + 2 * renewal["featured_unit_price_clp"],
        )

        yesterday = date.today() - timedelta(days=1)
        with local_server.connect_database() as connection:
            connection.execute(
                "UPDATE payments SET paid_at = ? WHERE owner_id = ?",
                (
                    paid_date_for_expiry(yesterday),
                    connection.execute(
                        "SELECT id FROM users WHERE email = ?",
                        ("publisher@example.test",),
                    ).fetchone()["id"],
                ),
            )
        _, account_after_expiry = self.request("/api/account", opener=self.publisher_opener)
        self.assertTrue(account_after_expiry["can_request_plan_renewal"])
        after_expiry_status, _ = self.request(
            "/api/account/plan-renewal",
            "POST",
            {"plan_id": "negocios_3"},
            self.publisher_opener,
        )
        self.assertEqual(after_expiry_status, 201)

    def test_registered_price_quote_is_preserved_when_admin_changes_plan_price(self):
        registration = {
            "full_name": "Comerciante Histórico",
            "email": "historico@example.test",
            "phone": "",
            "address": "Calle Uno 45, Parral",
            "password": "clave123",
            "plan_id": "esencial",
        }
        status, _ = self.request("/api/register", "POST", registration)
        self.assertEqual(status, 201)
        with local_server.connect_database() as connection:
            client_id = connection.execute(
                "SELECT id FROM users WHERE email = ?", (registration["email"],)
            ).fetchone()["id"]

        self.assertEqual(self.login_admin()[0], 200)
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": registration["email"], "password": registration["password"]},
                self.publisher_opener,
            )[0],
            200,
        )
        self.assertEqual(
            self.request("/api/account", opener=self.publisher_opener)[1]["client"]["address"],
            "Calle Uno 45, Parral",
        )
        update_status, _ = self.request(
            "/api/admin/pricing",
            "PUT",
            {
                "prices": [{
                    "price_type": "plan",
                    "plan_id": "esencial",
                    "duration_days": 30,
                    "amount_clp": 16000,
                }]
            },
            self.admin_opener,
        )
        self.assertEqual(update_status, 200)
        payment_status, payment = self.record_payment(client_id)
        self.assertEqual(payment_status, 201)
        self.assertEqual(payment["amount_clp"], 10000)

    def test_featured_event_is_snapshot_priced_and_visible_after_plan_expiry(self):
        business_id = self.create_story_business()
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": "publisher@example.test", "password": "publisher-password-local-123"},
                self.publisher_opener,
            )[0],
            200,
        )
        self.assertEqual(self.login_admin()[0], 200)
        self.assertEqual(
            self.request(
                "/api/admin/pricing",
                "PUT",
                {"prices": [{
                    "price_type": "featured_event",
                    "plan_id": "",
                    "duration_days": 1,
                    "amount_clp": 1750,
                }]},
                self.admin_opener,
            )[0],
            200,
        )
        status, request_data = self.request(
            "/api/account/featured-events",
            "POST",
            {"business_id": business_id, "duration_days": 1},
            self.publisher_opener,
        )
        self.assertEqual(status, 201)
        self.assertEqual(request_data["amount_clp"], 1750)
        confirm_status, _ = self.request(
            "/api/admin/featured-events/{}/confirm".format(request_data["event_id"]),
            "POST",
            {"payment_method": "cash"},
            self.admin_opener,
        )
        self.assertEqual(confirm_status, 200)
        with local_server.connect_database() as connection:
            connection.execute(
                "UPDATE payments SET paid_at = '2020-01-01T00:00:00' WHERE owner_id = (SELECT owner_id FROM businesses WHERE id = ?) AND plan_id IS NOT NULL",
                (business_id,),
            )
        portal_status, portal = self.request("/api/portal")
        self.assertEqual(portal_status, 200)
        self.assertIn(business_id, [item["id"] for item in portal["featuredShops"]])
        self.assertIn(
            1750,
            [item["amount_clp"] for item in self.request("/api/admin/payments", opener=self.admin_opener)[1]["payments"]],
        )

    def test_superfeatured_banner_payment_content_approval_and_admin_exception(self):
        self.assertEqual(self.login_admin()[0], 200)
        price_status, _ = self.request(
            "/api/admin/pricing",
            "PUT",
            {"prices": [{
                "price_type": "superfeatured_banner_day",
                "plan_id": "",
                "duration_days": 1,
                "amount_clp": 1500,
            }]},
            self.admin_opener,
        )
        self.assertEqual(price_status, 200)
        registration = {
            "full_name": "Banner Cliente",
            "email": "banner@example.test",
            "password": "clave123",
            "plan_id": "esencial",
            "superfeatured_banner_days": 2,
            "superfeatured_banner_title": "Oferta de temporada",
            "superfeatured_banner_brief": "",
            "superfeatured_banner_content_mode": "customer",
        }
        register_status, registered = self.request("/api/register", "POST", registration)
        self.assertEqual(register_status, 201)
        self.assertEqual(registered["superfeatured_banner_amount_clp"], 3000)
        banner_id = registered["superfeatured_banner_id"]
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": registration["email"], "password": registration["password"]},
                self.publisher_opener,
            )[0],
            200,
        )
        account_status, account = self.request("/api/account", opener=self.publisher_opener)
        self.assertEqual(account_status, 200)
        self.assertEqual(account["superfeatured_banners"][0]["status"], "pending_payment")
        self.assertEqual(account["superfeatured_banners"][0]["amount_clp"], 3000)

        square_banner = self.png_image(width=256, height=256)
        early_upload_status, _ = self.request_bytes(
            "/api/account/superfeatured-banners/{}/upload".format(banner_id),
            square_banner,
            "image/png",
            self.publisher_opener,
        )
        self.assertEqual(early_upload_status, 409)
        confirm_status, confirmed = self.request(
            "/api/admin/superfeatured-banners/{}/confirm".format(banner_id),
            "POST",
            {"payment_method": "cash"},
            self.admin_opener,
        )
        self.assertEqual(confirm_status, 200)
        self.assertEqual(confirmed["status"], "pending_design")
        non_square_status, non_square_error = self.request_bytes(
            "/api/account/superfeatured-banners/{}/upload".format(banner_id),
            self.png_image(),
            "image/png",
            self.publisher_opener,
        )
        self.assertEqual(non_square_status, 400)
        self.assertIn("cuadrado", non_square_error["error"])
        upload_status, uploaded = self.request_bytes(
            "/api/account/superfeatured-banners/{}/upload".format(banner_id),
            square_banner,
            "image/png",
            self.publisher_opener,
        )
        self.assertEqual(upload_status, 200)
        self.assertEqual(uploaded["status"], "pending_review")
        self.assertEqual(self.request("/api/portal")[1]["superfeaturedBanners"], [])

        approve_status, approved = self.request(
            "/api/admin/superfeatured-banners/{}/approve".format(banner_id),
            "POST",
            {},
            self.admin_opener,
        )
        self.assertEqual(approve_status, 200)
        self.assertEqual(approved["status"], "active")
        active_banners = self.request("/api/portal")[1]["superfeaturedBanners"]
        self.assertEqual([banner["id"] for banner in active_banners], [banner_id])
        payments = self.request("/api/admin/payments", opener=self.admin_opener)[1]["payments"]
        banner_payment = next(payment for payment in payments if payment["plan_name"] == "Banner superdestacado")
        self.assertEqual(banner_payment["amount_clp"], 3000)

        with local_server.connect_database() as connection:
            connection.execute(
                """
                UPDATE superfeatured_banners SET expires_at = ?
                WHERE id = ?
                """,
                ((datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(), banner_id),
            )
        self.assertEqual(self.request("/api/portal")[1]["superfeaturedBanners"], [])
        with local_server.connect_database() as connection:
            expired_status = connection.execute(
                "SELECT status FROM superfeatured_banners WHERE id = ?",
                (banner_id,),
            ).fetchone()["status"]
        self.assertEqual(expired_status, "expired")

        own_status, own_banner = self.request(
            "/api/admin/superfeatured-banners",
            "POST",
            {
                "title": "Banner municipal",
                "brief": "Aviso de Parral",
                "duration_days": 3,
            },
            self.admin_opener,
        )
        self.assertEqual(own_status, 201)
        own_id = own_banner["banner_id"]
        self.assertEqual(
            self.request_bytes(
                "/api/admin/superfeatured-banners/{}/upload".format(own_id),
                square_banner,
                "image/png",
                self.admin_opener,
            )[0],
            200,
        )
        own_approval_status, _ = self.request(
            "/api/admin/superfeatured-banners/{}/approve".format(own_id),
            "POST",
            {},
            self.admin_opener,
        )
        self.assertEqual(own_approval_status, 200)
        public_ids = [
            banner["id"] for banner in self.request("/api/portal")[1]["superfeaturedBanners"]
        ]
        self.assertIn(own_id, public_ids)

    def test_admin_can_feature_and_unfeature_any_active_publication(self):
        business_id = self.create_story_business(assign_membership=False)
        self.assertEqual(self.login_admin()[0], 200)
        admin_publications = self.request(
            "/api/admin/publications",
            opener=self.admin_opener,
        )[1]["publications"]
        listed_publication = next(
            publication for publication in admin_publications
            if publication["id"] == business_id
        )
        self.assertTrue(listed_publication["created_at"])
        self.assertEqual(listed_publication["paid_featured_status"], "")

        featured_status, _ = self.request(
            "/api/admin/publications/{}".format(business_id),
            "PUT",
            {"featured_by_admin": True},
            self.admin_opener,
        )
        self.assertEqual(featured_status, 200)
        portal_status, portal = self.request("/api/portal")
        self.assertEqual(portal_status, 200)
        self.assertIn(business_id, [item["id"] for item in portal["featuredShops"]])

        unfeatured_status, _ = self.request(
            "/api/admin/publications/{}".format(business_id),
            "PUT",
            {"featured_by_admin": False},
            self.admin_opener,
        )
        self.assertEqual(unfeatured_status, 200)
        _, updated_portal = self.request("/api/portal")
        self.assertNotIn(business_id, [item["id"] for item in updated_portal["featuredShops"]])

    def test_active_story_publications_are_in_featured_selection_and_sorted_first(self):
        active_story_business_id = self.create_story_business()
        now = datetime.now(timezone.utc)
        with local_server.connect_database() as connection:
            owner_id, category_id = connection.execute(
                "SELECT owner_id, category_id FROM businesses WHERE id = ?",
                (active_story_business_id,),
            ).fetchone()
            admin_featured_business_id = str(uuid.uuid4())
            admin_owned_story_business_id = str(uuid.uuid4())
            expired_story_business_id = str(uuid.uuid4())
            admin_owner_id = connection.execute(
                "SELECT id FROM users WHERE email = 'admin@example.test'"
            ).fetchone()["id"]
            connection.execute(
                """
                INSERT INTO businesses (
                    id, owner_id, category_id, name, slug, latitude, longitude,
                    status, featured_by_admin
                )
                VALUES (?, ?, ?, 'Destacado manual', ?, -36.14, -71.82, 'active', 1)
                """,
                (admin_featured_business_id, owner_id, category_id, "destacado-" + admin_featured_business_id[:8]),
            )
            connection.execute(
                """
                INSERT INTO businesses (
                    id, owner_id, category_id, name, slug, latitude, longitude, status
                )
                VALUES (?, ?, ?, 'Historia vencida', ?, -36.14, -71.82, 'active')
                """,
                (expired_story_business_id, owner_id, category_id, "vencida-" + expired_story_business_id[:8]),
            )
            connection.execute(
                """
                INSERT INTO businesses (
                    id, owner_id, category_id, name, slug, latitude, longitude, status
                )
                VALUES (?, ?, ?, 'Historia de administración', ?, -36.14, -71.82, 'active')
                """,
                (admin_owned_story_business_id, admin_owner_id, category_id, "historia-admin-" + admin_owned_story_business_id[:8]),
            )
            for business_id, expiry, count in (
                (active_story_business_id, now + timedelta(hours=12), 2),
                (admin_owned_story_business_id, now + timedelta(hours=12), 1),
                (expired_story_business_id, now - timedelta(minutes=1), 1),
            ):
                owner_id = connection.execute(
                    "SELECT owner_id FROM businesses WHERE id = ?",
                    (business_id,),
                ).fetchone()["owner_id"]
                for _ in range(count):
                    connection.execute(
                        """
                        INSERT INTO stories (
                            id, business_id, owner_id, story_type, text_content,
                            created_at, expires_at
                        )
                        VALUES (?, ?, ?, 'text', 'Historia de prueba', ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            business_id,
                            owner_id,
                            now.isoformat(timespec="seconds"),
                            expiry.isoformat(timespec="seconds"),
                        ),
                    )

        status, portal = self.request("/api/portal")
        self.assertEqual(status, 200)
        featured = portal["featuredShops"]
        featured_ids = [item["id"] for item in featured]
        self.assertIn(active_story_business_id, featured_ids)
        self.assertIn(admin_owned_story_business_id, featured_ids)
        self.assertIn(admin_featured_business_id, featured_ids)
        self.assertNotIn(expired_story_business_id, featured_ids)
        self.assertEqual(featured_ids[0], active_story_business_id)
        self.assertEqual(featured[0]["storyCount"], 2)

    def test_publisher_can_choose_publications_using_plan_featured_slots(self):
        business_id = self.create_story_business()
        with local_server.connect_database() as connection:
            connection.execute(
                """
                UPDATE client_plan_assignments
                SET featured_slots = 1
                WHERE client_id = (SELECT id FROM users WHERE email = ?)
                """,
                ("publisher@example.test",),
            )
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": "publisher@example.test", "password": "publisher-password-local-123"},
                self.publisher_opener,
            )[0],
            200,
        )

        status, response = self.request(
            "/api/account/featured-publications",
            "PUT",
            {"business_ids": [business_id]},
            self.publisher_opener,
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["featured_business_ids"], [business_id])
        _, portal = self.request("/api/portal")
        self.assertIn(business_id, [item["id"] for item in portal["featuredShops"]])

        clear_status, _ = self.request(
            "/api/account/featured-publications",
            "PUT",
            {"business_ids": []},
            self.publisher_opener,
        )
        self.assertEqual(clear_status, 200)
        _, cleared_portal = self.request("/api/portal")
        self.assertNotIn(business_id, [item["id"] for item in cleared_portal["featuredShops"]])

    def test_publisher_can_promote_multiple_publications_after_separate_payment(self):
        first_business_id = self.create_story_business()
        second_business_id = self.create_story_business(assign_membership=False)
        with local_server.connect_database() as connection:
            publisher_id = connection.execute(
                "SELECT id FROM users WHERE email = ?",
                ("publisher@example.test",),
            ).fetchone()["id"]
            connection.execute(
                "UPDATE client_plan_assignments SET plan_id = 'negocios_4' WHERE client_id = ?",
                (publisher_id,),
            )
            connection.execute(
                "UPDATE payments SET plan_id = 'negocios_4' WHERE owner_id = ?",
                (publisher_id,),
            )
        self.assertEqual(self.login_admin()[0], 200)
        self.assertEqual(
            self.request(
                "/api/admin/pricing",
                "PUT",
                {"prices": [{
                    "price_type": "featured_monthly",
                    "plan_id": "",
                    "duration_days": 30,
                    "amount_clp": 2300,
                }]},
                self.admin_opener,
            )[0],
            200,
        )
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": "publisher@example.test", "password": "publisher-password-local-123"},
                self.publisher_opener,
            )[0],
            200,
        )

        request_status, promotion = self.request(
            "/api/account/featured-publications",
            "POST",
            {"business_ids": [first_business_id, second_business_id]},
            self.publisher_opener,
        )
        self.assertEqual(request_status, 201, promotion)
        self.assertEqual(promotion["amount_clp"], 4600)
        self.assertEqual(promotion["unit_price_clp"], 2300)
        self.assertEqual(promotion["status"], "pending")
        portal_before = self.request("/api/portal")[1]
        self.assertFalse(
            {first_business_id, second_business_id}
            & {item["id"] for item in portal_before["featuredShops"]}
        )
        self.assertTrue(
            {first_business_id, second_business_id}
            <= {item["id"] for item in portal_before["shops"]}
        )

        admin_requests = self.request(
            "/api/admin/featured-publications",
            opener=self.admin_opener,
        )[1]["requests"]
        self.assertEqual(admin_requests[0]["publication_count"], 2)
        self.assertEqual(admin_requests[0]["amount_clp"], 4600)
        self.assertEqual(
            set(admin_requests[0]["business_ids"].split(",")),
            {first_business_id, second_business_id},
        )
        confirm_status, confirmed = self.request(
            "/api/admin/featured-publications/{}/confirm".format(promotion["request_id"]),
            "POST",
            {"payment_method": "cash"},
            self.admin_opener,
        )
        self.assertEqual(confirm_status, 200)
        self.assertEqual(confirmed["status"], "active")

        admin_publications = self.request(
            "/api/admin/publications",
            opener=self.admin_opener,
        )[1]["publications"]
        paid_publications = {
            publication["id"]: publication
            for publication in admin_publications
        }
        for business_id in (first_business_id, second_business_id):
            self.assertEqual(
                paid_publications[business_id]["paid_featured_status"],
                "active",
            )
            self.assertTrue(paid_publications[business_id]["paid_featured_expires_at"])

        portal_after = self.request("/api/portal")[1]
        self.assertTrue(
            {first_business_id, second_business_id}
            <= {item["id"] for item in portal_after["featuredShops"]}
        )
        self.assertTrue(
            {first_business_id, second_business_id}
            <= {item["id"] for item in portal_after["shops"]}
        )
        self.assertEqual(
            self.request("/api/account", opener=self.publisher_opener)[1]["publications"][0][
                "paid_featured_status"
            ],
            "active",
        )
        duplicate_status, duplicate = self.request(
            "/api/account/featured-publications",
            "POST",
            {"business_ids": [first_business_id]},
            self.publisher_opener,
        )
        self.assertEqual(duplicate_status, 400)
        self.assertIn("promoción pendiente o vigente", duplicate["error"])

        delete_status, deleted = self.request(
            "/api/account/publications/{}".format(first_business_id),
            "DELETE",
            opener=self.publisher_opener,
        )
        self.assertEqual(delete_status, 200)
        self.assertTrue(deleted["deleted"])
        portal_after_delete = self.request("/api/portal")[1]
        self.assertNotIn(
            first_business_id,
            {item["id"] for item in portal_after_delete["featuredShops"]},
        )
        self.assertIn(
            second_business_id,
            {item["id"] for item in portal_after_delete["featuredShops"]},
        )
        self.assertNotIn(
            first_business_id,
            {item["id"] for item in portal_after_delete["shops"]},
        )
        with local_server.connect_database() as connection:
            request_items = connection.execute(
                """
                SELECT items.business_id, requests.status, requests.expires_at
                FROM featured_publication_request_items items
                JOIN featured_publication_requests requests
                  ON requests.id = items.request_id
                """
            ).fetchall()
        self.assertEqual(
            [row["business_id"] for row in request_items],
            [second_business_id],
        )
        self.assertEqual(request_items[0]["status"], "active")
        self.assertGreater(
            datetime.fromisoformat(request_items[0]["expires_at"]),
            datetime.now(timezone.utc),
        )
        self.assertEqual(
            self.request(
                "/api/account/publications/{}".format(second_business_id),
                "DELETE",
                opener=self.publisher_opener,
            )[0],
            200,
        )
        portal_without_promoted_publications = self.request("/api/portal")[1]
        self.assertFalse(
            {first_business_id, second_business_id}
            & {item["id"] for item in portal_without_promoted_publications["featuredShops"]}
        )
        with local_server.connect_database() as connection:
            cancelled_request = connection.execute(
                "SELECT status FROM featured_publication_requests"
            ).fetchone()
            remaining_item_count = connection.execute(
                "SELECT COUNT(*) FROM featured_publication_request_items"
            ).fetchone()[0]
        self.assertEqual(cancelled_request["status"], "cancelled")
        self.assertEqual(remaining_item_count, 0)

    def test_admin_is_a_protected_client_owner_for_publications_and_events(self):
        self.assertEqual(self.login_admin()[0], 200)
        client_status, client_data = self.request(
            "/api/admin/clients",
            opener=self.admin_opener,
        )
        self.assertEqual(client_status, 200)
        admin_client = next(client for client in client_data["clients"] if client["is_admin"])
        self.assertEqual(admin_client["full_name"], "Administrador")
        update_status, update_response = self.request(
            "/api/admin/clients/{}".format(admin_client["id"]),
            "PUT",
            {
                "full_name": "No editar",
                "email": admin_client["email"],
                "phone": "",
                "plan_id": "esencial",
                "payment_method": "cash",
            },
            self.admin_opener,
        )
        self.assertEqual(update_status, 409)
        self.assertIn("no se puede editar", update_response["error"])
        delete_status, delete_response = self.request(
            "/api/admin/clients/{}".format(admin_client["id"]),
            "DELETE",
            opener=self.admin_opener,
        )
        self.assertEqual(delete_status, 409)
        self.assertIn("no se puede desactivar", delete_response["error"])

        _, created_category = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "Institucional", "image_url": "https://example.test/institucional.jpg"},
            self.admin_opener,
        )
        _, cover_upload = self.request_bytes(
            "/api/admin/business-cover-images",
            self.cover_gif(),
            "image/gif",
            self.admin_opener,
        )
        publication_payload = {
            "owner_id": admin_client["id"],
            "category_id": created_category["category"]["id"],
            "name": "Publicación municipal",
            "description": "Información institucional.",
            "address": "Parral",
            "phone": "+56912345678",
            "latitude": -36.14,
            "longitude": -71.82,
            "cover_image_url": cover_upload["image_url"],
        }
        created_status, created = self.request(
            "/api/admin/publications",
            "POST",
            publication_payload,
            self.admin_opener,
        )
        self.assertEqual(created_status, 201, created)
        activate_status, _ = self.request(
            "/api/admin/publications/{}".format(created["publication"]["id"]),
            "PUT",
            {"status": "active"},
            self.admin_opener,
        )
        self.assertEqual(activate_status, 200)
        missing_owner_status, missing_owner = self.request(
            "/api/admin/publications",
            "POST",
            {**publication_payload, "owner_id": ""},
            self.admin_opener,
        )
        self.assertEqual(missing_owner_status, 400)
        self.assertIn("cliente propietario", missing_owner["error"])

        event_status, event = self.request(
            "/api/admin/event-flash",
            "POST",
            {
                "title": "Evento institucional",
                "body": "Actividad organizada por la administración.",
                "duration_days": 3,
            },
            self.admin_opener,
        )
        self.assertEqual(event_status, 201)
        with local_server.connect_database() as connection:
            business_owner = connection.execute(
                "SELECT owner_id FROM businesses WHERE id = ?",
                (created["publication"]["id"],),
            ).fetchone()["owner_id"]
            event_owner = connection.execute(
                "SELECT owner_id FROM event_flash_posts WHERE id = ?",
                (event["id"],),
            ).fetchone()["owner_id"]
        self.assertEqual(business_owner, admin_client["id"])
        self.assertEqual(event_owner, admin_client["id"])
        portal = self.request("/api/portal")[1]
        self.assertIn(
            created["publication"]["id"],
            {item["id"] for item in portal["shops"]},
        )

    def test_admin_can_create_free_event_flash_without_category_assignment(self):
        self.assertEqual(self.login_admin()[0], 200)
        status, created = self.request(
            "/api/admin/event-flash",
            "POST",
            {
                "title": "Feria local",
                "body": "Encuentro comunitario.",
                "duration_days": 3,
                "target_url": "/eventos/feria",
            },
            self.admin_opener,
        )
        self.assertEqual(status, 201)
        portal_status, portal = self.request("/api/portal")
        self.assertEqual(portal_status, 200)
        self.assertEqual([post["id"] for post in portal["eventFlashPosts"]], [created["id"]])
        self.assertEqual(portal["eventFlashPosts"][0]["title"], "Feria local")

    def test_existing_database_migrates_business_email_column(self):
        original_database_path = init_local_db.DATABASE_PATH
        init_local_db.DATABASE_PATH = Path(self.temporary_directory.name) / "legacy.sqlite"
        try:
            legacy_schema = init_local_db.SCHEMA_PATH.read_text(encoding="utf-8").replace(
                "  email TEXT NOT NULL DEFAULT '',\n  whatsapp_phone",
                "  whatsapp_phone",
                1,
            )
            with init_local_db.connect_database() as connection:
                connection.executescript(legacy_schema)

            init_local_db.initialize_database()

            with init_local_db.connect_database() as connection:
                business_columns = {
                    row[1] for row in connection.execute("PRAGMA table_info(businesses)").fetchall()
                }
            self.assertIn("email", business_columns)
        finally:
            init_local_db.DATABASE_PATH = original_database_path

    def test_admin_payment_records_amount_date_method_and_one_month_period(self):
        self.assertEqual(self.login_admin()[0], 200)
        _, created = self.request(
            "/api/admin/clients",
            "POST",
            {
                "full_name": "Pagador Local",
                "email": "periodo@example.test",
                "password": "clave123",
                "plan_id": "destacado",
                "payment_method": "virtual",
            },
            self.admin_opener,
        )
        client_id = created["client"]["id"]
        future_status, _ = self.record_payment(
            client_id,
            (date.today() + timedelta(days=1)).isoformat(),
        )
        self.assertEqual(future_status, 400)

        paid_at = date.today().isoformat()
        status, response = self.record_payment(client_id, paid_at, "virtual")
        self.assertEqual(status, 201)
        self.assertTrue(response["membership"]["is_paid"])
        self.assertEqual(response["membership"]["paid_at"], paid_at)
        expected_expiry = local_server.add_one_month(date.today()).isoformat()
        self.assertEqual(response["membership"]["expires_on"], expected_expiry)

        _, payments = self.request("/api/admin/payments", opener=self.admin_opener)
        self.assertEqual(payments["payments"][0]["amount_clp"], 18000)
        self.assertEqual(payments["payments"][0]["payment_method"], "virtual")

    def test_membership_reminders_are_daily_from_five_days_before_until_expiry(self):
        self.assertEqual(self.login_admin()[0], 200)
        _, created = self.request(
            "/api/admin/clients",
            "POST",
            {
                "full_name": "Avisos Local",
                "email": "avisos@example.test",
                "password": "clave123",
                "plan_id": "esencial",
                "payment_method": "cash",
            },
            self.admin_opener,
        )
        client_id = created["client"]["id"]
        paid_date = date(2025, 12, 6)
        with local_server.connect_database() as connection:
            connection.execute(
                """
                INSERT INTO payments (id, owner_id, plan_id, amount_clp, status, paid_at)
                VALUES (?, ?, 'esencial', 10000, 'approved', ?)
                """,
                (str(uuid.uuid4()), client_id, paid_date.isoformat() + "T00:00:00"),
            )

        settings = {"host": "smtp.example.test", "port": 587, "username": "x", "password": "x", "sender": "x@example.test", "public_url": "https://example.test"}
        with patch.object(local_server, "password_reset_email_settings", return_value=settings), patch.object(
            local_server, "send_membership_reminder_email"
        ) as send_email:
            before_window = local_server.send_due_membership_reminders(date(2025, 12, 31))
            first_day = local_server.send_due_membership_reminders(date(2026, 1, 1))
            duplicate_same_day = local_server.send_due_membership_reminders(date(2026, 1, 1))
            expiry_day = local_server.send_due_membership_reminders(date(2026, 1, 6))

        self.assertEqual(before_window, 0)
        self.assertEqual(first_day, 1)
        self.assertEqual(duplicate_same_day, 0)
        self.assertEqual(expiry_day, 1)
        self.assertEqual(send_email.call_count, 2)

    def test_public_registration_creates_a_publisher_with_an_unpaid_selected_plan(self):
        registration = {
            "full_name": "Comerciante Nuevo",
            "email": "nuevo@example.test",
            "phone": "+56 9 1234 5678",
            "password": "clave123",
            "plan_id": "esencial",
            "featured_slots": 1,
        }
        status, response = self.request("/api/register", "POST", registration)
        self.assertEqual(status, 201)
        self.assertTrue(response["ok"])

        duplicate_status, duplicate = self.request("/api/register", "POST", registration)
        self.assertEqual(duplicate_status, 409)
        self.assertIn("Ya existe", duplicate["error"])

        login_status, _ = self.request(
            "/api/session",
            "POST",
            {"email": registration["email"], "password": registration["password"]},
            self.publisher_opener,
        )
        self.assertEqual(login_status, 200)
        account_status, account = self.request("/api/account", opener=self.publisher_opener)
        self.assertEqual(account_status, 200)
        self.assertEqual(account["client"]["full_name"], registration["full_name"])
        self.assertEqual(account["plan"]["id"], "esencial")
        self.assertEqual(account["plan"]["featured_slots"], 1)
        self.assertFalse(account["is_paid"])
        self.assertFalse(account["can_publish"])

    def test_free_site_mode_registers_one_publication_without_creating_charges(self):
        self.assertEqual(self.login_admin()[0], 200)
        _, pricing = self.request("/api/admin/pricing", opener=self.admin_opener)
        price_save_status, price_saved = self.request(
            "/api/admin/pricing",
            "PUT",
            {"prices": pricing["prices"]},
            self.admin_opener,
        )
        self.assertEqual(price_save_status, 200)
        self.assertEqual(price_saved["site_mode"], "paid")
        save_status, saved = self.request(
            "/api/admin/pricing",
            "PUT",
            {"site_mode": "free"},
            self.admin_opener,
        )
        self.assertEqual(save_status, 200)
        self.assertEqual(saved["site_mode"], "free")
        portal = self.request("/api/portal")[1]
        self.assertEqual(portal["siteMode"], "free")
        self.assertEqual(portal["plans"], [])
        self.assertEqual(portal["featuredPricePerPublication"], 0)

        admin_client_status, admin_client_response = self.request(
            "/api/admin/clients",
            "POST",
            {
                "full_name": "Cliente gratuito desde Administración",
                "email": "admin-gratis@example.test",
                "password": "clave123",
                "plan_id": "",
                "featured_slots": 0,
            },
            self.admin_opener,
        )
        self.assertEqual(admin_client_status, 201, admin_client_response)
        admin_client_id = admin_client_response["client"]["id"]
        self.assertEqual(admin_client_response["client"]["site_mode"], "free")
        self.assertEqual(admin_client_response["client"]["plan_id"], "")
        with local_server.connect_database() as connection:
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM client_plan_assignments WHERE client_id = ?",
                (admin_client_id,),
            ).fetchone())
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM payments WHERE owner_id = ?",
                    (admin_client_id,),
                ).fetchone()[0],
                0,
            )

        registration = {
            "full_name": "Comerciante gratuito",
            "email": "gratuito@example.test",
            "password": "clave123",
            "plan_id": "",
            "featured_slots": 0,
        }
        register_status, registered = self.request(
            "/api/register",
            "POST",
            registration,
        )
        self.assertEqual(register_status, 201)
        self.assertEqual(registered["site_mode"], "free")
        self.assertEqual(registered["superfeatured_banner_amount_clp"], 0)

        free_opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": registration["email"], "password": registration["password"]},
                free_opener,
            )[0],
            200,
        )
        account_status, account = self.request("/api/account", opener=free_opener)
        self.assertEqual(account_status, 200)
        self.assertEqual(account["site_mode"], "free")
        self.assertEqual(account["plan"]["name"], "Gratuito")
        self.assertTrue(account["is_paid"])
        self.assertTrue(account["can_publish"])
        self.assertEqual(account["business_limit"], 1)
        self.assertEqual(account["available_plans"], [])
        with local_server.connect_database() as connection:
            client_id = connection.execute(
                "SELECT id FROM users WHERE email = ?",
                (registration["email"],),
            ).fetchone()["id"]

        _, category = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "Gratis", "image_url": "https://example.test/gratis.jpg"},
            self.admin_opener,
        )
        _, cover_upload = self.request_bytes(
            "/api/account/business-cover-images",
            self.cover_gif(),
            "image/gif",
            free_opener,
        )
        publication = {
            "category_id": category["category"]["id"],
            "name": "Comercio gratuito",
            "cover_image_url": cover_upload["image_url"],
            "latitude": -36.14,
            "longitude": -71.82,
            "photos": [],
            "social_links": {},
        }
        publication_status, publication_response = self.request(
            "/api/account/publications",
            "POST",
            publication,
            free_opener,
        )
        self.assertEqual(publication_status, 201, publication_response)
        second_status, second_response = self.request(
            "/api/account/publications",
            "POST",
            {**publication, "name": "Segunda ficha"},
            free_opener,
        )
        self.assertEqual(second_status, 409)
        self.assertIn("una sola publicación", second_response["error"])
        self.assertEqual(
            self.request(
                "/api/account/plan-renewal",
                "POST",
                {"plan_id": "esencial"},
                free_opener,
            )[0],
            409,
        )
        self.assertEqual(self.record_payment(client_id)[0], 409)

        with local_server.connect_database() as connection:
            self.assertIsNone(connection.execute(
                "SELECT 1 FROM client_plan_assignments WHERE client_id = ?",
                (client_id,),
            ).fetchone())
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM payments WHERE owner_id = ?",
                    (client_id,),
                ).fetchone()[0],
                0,
            )

        paid_status, _ = self.request(
            "/api/admin/pricing",
            "PUT",
            {"site_mode": "paid"},
            self.admin_opener,
        )
        self.assertEqual(paid_status, 200)
        account_status, account = self.request("/api/account", opener=free_opener)
        self.assertEqual(account_status, 200)
        self.assertEqual(account["site_mode"], "paid")
        self.assertTrue(account["can_request_plan_renewal"])

    def test_admin_story_limit_public_visibility_and_authorized_deletion(self):
        business_id = self.create_story_business()
        other_business_id = self.create_story_business(assign_membership=False)
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": "publisher@example.test", "password": "publisher-password-local-123"},
                self.publisher_opener,
            )[0],
            200,
        )
        self.assertEqual(
            self.request(
                "/api/account/stories",
                "POST",
                {"business_id": business_id, "text": "Publicación no autorizada"},
                self.publisher_opener,
            )[0],
            404,
        )
        self.assertEqual(self.login_admin()[0], 200)
        story_ids = []
        for number in range(5):
            status, response = self.request(
                "/api/stories",
                "POST",
                {"business_id": business_id, "text": "Historia {}".format(number + 1)},
                self.admin_opener,
            )
            self.assertEqual(status, 201)
            story_ids.append(response["story"]["id"])

        limit_status, limit_response = self.request(
            "/api/stories",
            "POST",
            {"business_id": business_id, "text": "Historia adicional"},
            self.admin_opener,
        )
        self.assertEqual(limit_status, 400)
        self.assertIn("máximo de 5", limit_response["error"])
        other_business_status, other_business_story = self.request(
            "/api/stories",
            "POST",
            {"business_id": other_business_id, "text": "Historia de otro local"},
            self.admin_opener,
        )
        self.assertEqual(other_business_status, 201)
        other_quota_status, other_quota = self.request(
            "/api/admin/stories/{}".format(other_business_id),
            opener=self.admin_opener,
        )
        self.assertEqual(other_quota_status, 200)
        self.assertEqual(other_quota["stories_remaining_today"], 4)
        self.assertTrue(other_business_story["story"]["id"])

        public_status, public_stories = self.request("/api/stories/{}".format(business_id))
        self.assertEqual(public_status, 200)
        self.assertEqual(len(public_stories["stories"]), 5)
        self.assertTrue(all(not story["can_delete"] for story in public_stories["stories"]))
        self.assertEqual(
            self.request(
                "/api/stories/{}".format(business_id),
                opener=self.admin_opener,
            )[1]["stories_remaining_today"],
            0,
        )
        owner_status, owner_stories = self.request(
            "/api/stories/{}".format(business_id),
            opener=self.publisher_opener,
        )
        self.assertEqual(owner_status, 200)
        self.assertTrue(all(story["can_delete"] for story in owner_stories["stories"]))

        other_opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        other_id = str(uuid.uuid4())
        with local_server.connect_database() as connection:
            connection.execute(
                "INSERT INTO users (id, email, full_name, password_hash) VALUES (?, ?, ?, ?)",
                (
                    other_id,
                    "other-publisher@example.test",
                    "Other Publisher",
                    local_server.encode_password("other-publisher-password-123"),
                ),
            )
            connection.execute(
                "INSERT INTO user_roles (user_id, role) VALUES (?, 'publisher')",
                (other_id,),
            )
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": "other-publisher@example.test", "password": "other-publisher-password-123"},
                other_opener,
            )[0],
            200,
        )
        other_delete_status, _ = self.request(
            "/api/stories/{}".format(story_ids[0]),
            "DELETE",
            opener=other_opener,
        )
        self.assertEqual(other_delete_status, 403)
        owner_delete_status, _ = self.request(
            "/api/stories/{}".format(story_ids[0]),
            "DELETE",
            opener=self.publisher_opener,
        )
        self.assertEqual(owner_delete_status, 200)
        admin_delete_status, _ = self.request(
            "/api/stories/{}".format(story_ids[1]),
            "DELETE",
            opener=self.admin_opener,
        )
        self.assertEqual(admin_delete_status, 200)
        portal = self.request("/api/portal")[1]
        self.assertEqual(next(shop for shop in portal["shops"] if shop["id"] == business_id)["storyCount"], 3)

    def test_story_creation_requires_login_and_limits_publishers_to_their_own_businesses(self):
        business_id = self.create_story_business()
        other_user_id = str(uuid.uuid4())
        with local_server.connect_database() as connection:
            connection.execute(
                "INSERT INTO users (id, email, full_name, password_hash) VALUES (?, ?, ?, ?)",
                (
                    other_user_id,
                    "other-business-owner@example.test",
                    "Other Business Owner",
                    local_server.encode_password("other-business-owner-password-123"),
                ),
            )
            connection.execute(
                "INSERT INTO user_roles (user_id, role) VALUES (?, 'publisher')",
                (other_user_id,),
            )
        other_business_id = self.create_story_business("other-business-owner@example.test")

        anonymous_status, anonymous_data = self.request("/api/stories/{}".format(business_id))
        self.assertEqual(anonymous_status, 200)
        self.assertFalse(anonymous_data["can_add_story"])
        anonymous_portal = self.request("/api/portal")[1]
        anonymous_shop = next(shop for shop in anonymous_portal["shops"] if shop["id"] == business_id)
        self.assertFalse(anonymous_shop["canAddStory"])
        anonymous_publish_status, _ = self.request(
            "/api/stories",
            "POST",
            {"business_id": business_id, "text": "No se debe publicar sin iniciar sesión"},
        )
        self.assertEqual(anonymous_publish_status, 401)
        anonymous_upload_status, _ = self.request_bytes(
            "/api/stories/images",
            self.cover_gif(),
            "image/gif",
        )
        self.assertEqual(anonymous_upload_status, 401)

        owner_login_status, _ = self.request(
            "/api/session",
            "POST",
            {"email": "publisher@example.test", "password": "publisher-password-local-123"},
            self.publisher_opener,
        )
        self.assertEqual(owner_login_status, 200)
        owner_stories_status, owner_stories = self.request(
            "/api/stories/{}".format(business_id),
            opener=self.publisher_opener,
        )
        self.assertEqual(owner_stories_status, 200)
        self.assertTrue(owner_stories["can_add_story"])
        owner_portal = self.request("/api/portal", opener=self.publisher_opener)[1]
        owner_shop = next(shop for shop in owner_portal["shops"] if shop["id"] == business_id)
        self.assertTrue(owner_shop["canAddStory"])
        other_business_status, other_business_response = self.request(
            "/api/stories",
            "POST",
            {"business_id": other_business_id, "text": "No es mi local"},
            self.publisher_opener,
        )
        self.assertEqual(other_business_status, 400)
        self.assertIn("propios locales", other_business_response["error"])

        image_status, image_upload = self.request_bytes(
            "/api/stories/images",
            self.cover_gif(),
            "image/gif",
            self.publisher_opener,
        )
        self.assertEqual(image_status, 201)
        create_status, created = self.request(
            "/api/stories",
            "POST",
            {
                "business_id": business_id,
                "text": "Texto sobre la imagen",
                "image_url": image_upload["media_url"],
            },
            self.publisher_opener,
        )
        self.assertEqual(create_status, 201)
        self.assertEqual(created["story"]["text"], "Texto sobre la imagen")
        self.assertEqual(created["story"]["image_url"], image_upload["media_url"])
        self.assertEqual(created["stories_remaining_today"], 4)

        admin_status, _ = self.login_admin()
        self.assertEqual(admin_status, 200)
        admin_stories_status, admin_stories = self.request(
            "/api/stories/{}".format(other_business_id),
            opener=self.admin_opener,
        )
        self.assertEqual(admin_stories_status, 200)
        self.assertTrue(admin_stories["can_add_story"])
        music_status, music_error = self.request(
            "/api/stories",
            "POST",
            {
                "business_id": other_business_id,
                "text": "Historia con música no permitida",
                "audio_url": "/uploads/stories/example.mp3",
            },
            self.admin_opener,
        )
        self.assertEqual(music_status, 400)
        self.assertIn("no admiten música", music_error["error"])

    def test_expired_stories_are_removed_from_public_listing(self):
        business_id = self.create_story_business()
        self.assertEqual(self.login_admin()[0], 200)
        story_id, media_path, thumbnail_path = self.create_uploaded_image_story(business_id)
        expired_at = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(timespec="seconds")
        with local_server.connect_database() as connection:
            connection.execute(
                "UPDATE stories SET expires_at = ? WHERE id = ?",
                (expired_at, story_id),
            )

        status, response = self.request("/api/stories/{}".format(business_id))
        self.assertEqual(status, 200)
        self.assertEqual(response["stories"], [])
        with local_server.connect_database() as connection:
            remaining = connection.execute(
                "SELECT COUNT(*) FROM stories WHERE id = ?",
                (story_id,),
            ).fetchone()[0]
        self.assertEqual(remaining, 0)
        self.assertFalse(media_path.exists())
        self.assertFalse(thumbnail_path.exists())

    def test_expired_story_media_removal_failure_is_retried(self):
        business_id = self.create_story_business()
        self.assertEqual(self.login_admin()[0], 200)
        story_id, media_path, thumbnail_path = self.create_uploaded_image_story(business_id)
        expired_at = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(timespec="seconds")
        with local_server.connect_database() as connection:
            connection.execute(
                "UPDATE stories SET expires_at = ? WHERE id = ?",
                (expired_at, story_id),
            )

        original_unlink = Path.unlink

        def fail_media_unlink(path, *args, **kwargs):
            if path == media_path:
                raise OSError("permission denied")
            return original_unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", new=fail_media_unlink):
            local_server.cleanup_expired_stories()

        with local_server.connect_database() as connection:
            remaining = connection.execute(
                "SELECT COUNT(*) FROM stories WHERE id = ?",
                (story_id,),
            ).fetchone()[0]
        self.assertEqual(remaining, 1)
        self.assertTrue(media_path.exists())

        local_server.cleanup_expired_stories()
        with local_server.connect_database() as connection:
            remaining = connection.execute(
                "SELECT COUNT(*) FROM stories WHERE id = ?",
                (story_id,),
            ).fetchone()[0]
        self.assertEqual(remaining, 0)
        self.assertFalse(media_path.exists())
        self.assertFalse(thumbnail_path.exists())

    @patch("server.urlopen")
    def test_public_indicators_are_cached_and_returned(self, urlopen_mock):
        provider_data = {
            "dolar": {"valor": 950.25},
            "uf": {"valor": 39_000.12},
            "utm": {"valor": 67_800.0},
        }
        urlopen_mock.return_value = io.BytesIO(json.dumps(provider_data).encode("utf-8"))

        status, data = self.request("/api/indicators")
        cached_status, cached_data = self.request("/api/indicators")

        self.assertEqual(status, 200)
        self.assertEqual(data["indicators"], {"dolar": 950.25, "uf": 39_000.12, "utm": 67_800.0})
        self.assertEqual(cached_status, 200)
        self.assertEqual(cached_data["indicators"], data["indicators"])
        self.assertEqual(urlopen_mock.call_count, 1)

    @patch("server.urlopen", side_effect=OSError("provider unavailable"))
    def test_indicator_provider_errors_return_a_gateway_error(self, _urlopen_mock):
        status, data = self.request("/api/indicators")
        self.assertEqual(status, 502)
        self.assertIn("No se pudieron consultar", data["error"])

    @patch("server.urlopen")
    def test_news_feed_reports_errors_when_parral_site_is_unavailable(self, urlopen_mock):
        urlopen_mock.side_effect = OSError("municipal site unavailable")
        status, data = self.request("/api/news")
        self.assertEqual(status, 502)
        self.assertEqual(data["news"], [])
        self.assertEqual(data["sourceUrl"], local_server.NEWS_SOURCE_URL)

    @unittest.skip("La fuente del feed ahora es el sitio oficial de Parral.")
    @patch("server.urlopen")
    def test_news_feed_filters_old_articles_and_caches_newsdata_results(self, urlopen_mock):
        now = datetime.now(timezone.utc)
        articles = [
            {
                "article_id": "recent-1",
                "title": "Titular reciente",
                "description": "Texto completo de la noticia.",
                "pubDate": (now - timedelta(hours=1)).isoformat(),
                "image_url": "https://news.example/photo.jpg",
                "link": "https://news.example/recent-1",
                "source_name": "Medio local",
            },
            {
                "article_id": "recent-2",
                "title": "Segundo titular",
                "description": "Texto de otra noticia",
                "pubDate": (now - timedelta(days=2)).isoformat(),
                "image_url": "https://news.example/second.jpg",
                "link": "https://news.example/recent-2",
                "source_name": "Otro medio",
            },
            {
                "article_id": "old",
                "title": "Noticia antigua",
                "description": "Texto antiguo",
                "pubDate": (now - timedelta(days=8)).isoformat(),
                "image_url": "https://news.example/old.jpg",
                "link": "https://news.example/old",
                "source_name": "Otro medio",
            },
            {
                "article_id": "without-image",
                "title": "Noticia sin fotografía",
                "description": "Sin fotografía disponible",
                "pubDate": (now - timedelta(hours=2)).isoformat(),
                "link": "https://news.example/without-image",
                "source_name": "Otro medio",
            },
        ]
        urlopen_mock.return_value = FakeHttpResponse(
            json.dumps({"status": "success", "results": articles}).encode("utf-8"),
            "https://newsdata.io/api/2/news",
        )

        with patch.dict(os.environ, {"NEWSDATA_API_KEY": "test-newsdata-key"}):
            status, data = self.request("/api/news")
            cached_status, cached_data = self.request("/api/news")

        self.assertEqual(status, 200)
        self.assertEqual([item["id"] for item in data["news"]], ["recent-1", "recent-2"])
        self.assertEqual(data["news"][0]["title"], "Titular reciente")
        self.assertEqual(data["news"][0]["body"], "Texto completo de la noticia.")
        self.assertEqual(data["news"][1]["imageUrl"], "https://news.example/second.jpg")
        self.assertEqual(data["news"][0]["sourceName"], "Medio local")
        self.assertEqual(cached_status, 200)
        self.assertEqual(cached_data["news"], data["news"])
        self.assertEqual(urlopen_mock.call_count, 1)
        request_query = parse_qs(urlsplit(urlopen_mock.call_args.args[0].full_url).query)
        self.assertEqual(request_query["apikey"], ["test-newsdata-key"])
        self.assertEqual(request_query["q_in_title"], [local_server.NEWS_QUERY])
        self.assertEqual(request_query["country"], [local_server.NEWS_COUNTRY])

    @patch("server.urlopen")
    def test_news_feed_reads_and_caches_news_from_parral_municipal_site(self, urlopen_mock):
        municipal_html = """
            <section><h2>Parral al día</h2><div class="noticias">
              <div class="card">
                <img src="img/noticias/noticia1.jpg">
                <div>
                  <h3>MANTENCIÓN DE MULTICANCHA ALAMEDA LAS DELICIAS.</h3>
                  <p>La multicancha frente al Gimnasio Municipal permanecerá cerrada esta semana.</p>
                  <a href="https://www.facebook.com/parralmunicipio/posts/123">Ver publicación</a>
                </div>
              </div>
            </div></section>
        """.encode("utf-8")
        urlopen_mock.return_value = FakeHttpResponse(
            municipal_html,
            "https://www.parral.cl/",
        )

        status, data = self.request("/api/news")
        cached_status, cached_data = self.request("/api/news")

        self.assertEqual(status, 200)
        self.assertEqual(data["sourceUrl"], "https://www.parral.cl/")
        self.assertEqual(data["sourceName"], "Municipalidad de Parral")
        self.assertEqual(len(data["news"]), 1)
        news = data["news"][0]
        self.assertEqual(news["title"], "MANTENCIÓN DE MULTICANCHA ALAMEDA LAS DELICIAS.")
        self.assertEqual(
            news["body"],
            "La multicancha frente al Gimnasio Municipal permanecerá cerrada esta semana.",
        )
        self.assertEqual(news["imageUrl"], "https://www.parral.cl/img/noticias/noticia1.jpg")
        self.assertEqual(news["sourceUrl"], "https://www.facebook.com/parralmunicipio/posts/123")
        self.assertEqual(news["sourceName"], "Municipalidad de Parral")
        self.assertEqual(news["createdAt"], "")
        self.assertEqual(cached_status, 200)
        self.assertEqual(cached_data["news"], data["news"])
        self.assertEqual(urlopen_mock.call_count, 1)
        self.assertEqual(urlopen_mock.call_args.args[0].full_url, "https://www.parral.cl/")

    @patch("server.urlopen")
    def test_mascot_fact_endpoint_interleaves_sources_and_summarizes_local_news(self, urlopen_mock):
        municipal_html = """
            <div class="card"><div>
                <h3>REALIZAN FERIA COMUNITARIA POR LA INFANCIA EN PARRAL</h3>
                <p>La Oficina Local de la Niñez realizó una actividad para la comunidad.</p>
            </div></div>
            <div class="card"><div>
                <h3>ACTIVIDAD DEPORTIVA PARA LA COMUNIDAD</h3>
                <p>Una actividad reunió a vecinos de distintos sectores.</p>
            </div></div>
        """.encode("utf-8")
        nobel_html = b"""
            <html><body><p>Pablo Neruda was born on 12 July, 1904,
            in the town of Parral in Chile.</p></body></html>
        """
        urlopen_mock.side_effect = [
            FakeHttpResponse(municipal_html, local_server.MASCOT_MUNICIPAL_SOURCE_URL),
            FakeHttpResponse(nobel_html, local_server.MASCOT_NOBEL_SOURCE_URL),
        ]

        first_status, first = self.request("/api/mascot/fact")
        second_status, second = self.request("/api/mascot/fact")
        third_status, third = self.request("/api/mascot/fact")
        fourth_status, fourth = self.request("/api/mascot/fact")

        self.assertEqual(first_status, 200)
        self.assertEqual(first["fact"]["text"], "En Parral: realizan feria comunitaria por la infancia.")
        self.assertEqual(first["fact"]["sourceUrl"], local_server.MASCOT_MUNICIPAL_SOURCE_URL)
        self.assertEqual(second_status, 200)
        self.assertEqual(second["fact"]["text"], "Parral es la ciudad natal del poeta Pablo Neruda, nacido en 1904.")
        self.assertEqual(second["fact"]["sourceUrl"], local_server.MASCOT_NOBEL_SOURCE_URL)
        self.assertEqual(third_status, 200)
        self.assertEqual(third["fact"]["text"], "En Parral: actividad deportiva para la comunidad.")
        self.assertEqual(fourth_status, 200)
        self.assertEqual(fourth["fact"]["text"], first["fact"]["text"])
        self.assertEqual(urlopen_mock.call_count, 2)

    @patch("server.urlopen", side_effect=OSError("official sources unavailable"))
    def test_mascot_fact_endpoint_reports_source_failure_and_limits_retries(self, urlopen_mock):
        status, data = self.request("/api/mascot/fact")
        retry_status, retry = self.request("/api/mascot/fact")

        self.assertEqual(status, 502)
        self.assertIn("No se pudo verificar", data["error"])
        self.assertEqual(retry_status, 502)
        self.assertIn("fuentes oficiales", retry["error"])
        self.assertEqual(urlopen_mock.call_count, 2)

    def test_admin_created_category_is_persisted_and_returned_to_catalog(self):
        self.assertEqual(self.login_admin()[0], 200)
        status, created = self.request(
            "/api/admin/categories",
            "POST",
            {
                "name": "Artesanía",
                "eyebrow": "HECHO EN PARRAL",
                "image_url": "https://example.test/artesania.jpg",
            },
            self.admin_opener,
        )
        self.assertEqual(status, 201)
        portal_status, portal = self.request("/api/portal")
        self.assertEqual(portal_status, 200)
        self.assertEqual(
            [
                category["id"]
                for category in portal["categories"]
                if category["showInExplore"]
            ],
            [created["category"]["id"]],
        )
        self.assertFalse(
            next(
                category for category in portal["categories"]
                if category["id"] == "eventos"
            )["showInExplore"]
        )

    def test_category_creation_requires_admin_session(self):
        status, data = self.request(
            "/api/admin/categories",
            "POST",
            {
                "name": "Privada",
                "image_url": "https://example.test/privada.jpg",
            },
        )
        self.assertEqual(status, 401)
        self.assertIn("Inicia sesión", data["error"])

    def test_admin_can_upload_category_image_and_save_its_storage_path(self):
        self.assertEqual(self.login_admin()[0], 200)
        image_bytes = self.png_image()
        upload_status, upload = self.request_bytes(
            "/api/admin/category-images",
            image_bytes,
            "image/png",
            self.admin_opener,
        )
        self.assertEqual(upload_status, 201)
        self.assertTrue(upload["image_url"].startswith("/uploads/categories/"))

        category_status, category = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "Artesanía", "image_url": upload["image_url"]},
            self.admin_opener,
        )
        self.assertEqual(category_status, 201)
        self.assertEqual(category["category"]["image"], upload["image_url"])
        self.assertTrue((local_server.ROOT / upload["image_url"].lstrip("/")).is_file())

    def test_admin_can_upload_business_gallery_and_publish_social_contacts(self):
        self.assertEqual(self.login_admin()[0], 200)
        _, created_category = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "Servicios", "image_url": "https://example.test/servicios.jpg"},
            self.admin_opener,
        )
        _, created_client = self.request(
            "/api/admin/clients",
            "POST",
            {
                "full_name": "Comerciante Local",
                "email": "galeria@example.test",
                "password": "clave123",
                "plan_id": "esencial",
                "payment_method": "virtual",
            },
            self.admin_opener,
        )
        cover_status, cover_upload = self.request_bytes(
            "/api/admin/business-cover-images",
            self.cover_gif(),
            "image/gif",
            self.admin_opener,
        )
        self.assertEqual(cover_status, 201)
        cover_url = cover_upload["image_url"]
        image_urls = []
        for image in (self.png_image(color="#347342"), self.png_image(color="#e7bb55")):
            upload_status, upload = self.request_bytes(
                "/api/admin/business-images",
                image,
                "image/png",
                self.admin_opener,
            )
            self.assertEqual(upload_status, 201)
            image_urls.append(upload["image_url"])
            self.assertTrue((local_server.ROOT / upload["image_url"].lstrip("/")).is_file())

        payload = {
            "owner_id": created_client["client"]["id"],
            "category_id": created_category["category"]["id"],
            "name": "Café de Parral",
            "email": "cafe@example.test",
            "phone": "+56 9 1234 5678",
            "whatsapp_phone": "+56 9 8765 4321",
            "logo_url": image_urls[0],
            "cover_image_url": cover_url,
            "latitude": -36.14,
            "longitude": -71.82,
            "photos": image_urls,
            "social_links": {
                "instagram": "https://instagram.com/cafe.parral",
                "facebook": "https://facebook.com/cafe.parral",
                "website": "https://cafe.example.test",
            },
        }
        status, created = self.request(
            "/api/admin/publications",
            "POST",
            payload,
            self.admin_opener,
        )
        self.assertEqual(status, 201)
        self.assertEqual(created["publication"]["photos"], image_urls)
        self.assertEqual(created["publication"]["whatsapp_phone"], "56987654321")

        with local_server.connect_database() as connection:
            row = connection.execute(
                """
                SELECT email, logo_url, cover_image_url, gallery_urls_json, social_links_json,
                       whatsapp_phone
                FROM businesses WHERE id = ?
                """,
                (created["publication"]["id"],),
            ).fetchone()
            self.assertEqual(row["email"], "cafe@example.test")
            self.assertEqual(row["logo_url"], image_urls[0])
        self.assertEqual(row["cover_image_url"], cover_url)
        self.assertEqual(json.loads(row["gallery_urls_json"]), image_urls)
        self.assertEqual(json.loads(row["social_links_json"]), payload["social_links"])
        self.assertEqual(row["whatsapp_phone"], "56987654321")

        payment_status, payment = self.record_payment(created_client["client"]["id"])
        self.assertEqual(payment_status, 201)
        self.assertTrue(payment["membership"]["is_paid"])
        publish_status, _ = self.request(
            "/api/admin/publications/{}".format(created["publication"]["id"]),
            "PUT",
            {"status": "active"},
            self.admin_opener,
        )
        self.assertEqual(publish_status, 200)
        portal_status, portal = self.request("/api/portal")
        self.assertEqual(portal_status, 200)
        shop = portal["shops"][0]
        self.assertEqual(shop["photos"], image_urls)
        self.assertEqual(shop["coverImage"], cover_url)
        self.assertEqual(shop["logoImage"], image_urls[0])
        self.assertEqual(shop["email"], "cafe@example.test")
        self.assertEqual(shop["whatsappPhone"], "56987654321")
        self.assertEqual(shop["socials"], payload["social_links"])

    def test_cover_upload_requires_admin_and_accepts_rectangular_images(self):
        unauthorized_status, _ = self.request_bytes(
            "/api/admin/business-cover-images",
            self.cover_gif(),
            "image/gif",
        )
        self.assertEqual(unauthorized_status, 401)
        self.assertEqual(self.login_admin()[0], 200)

        small_status, small = self.request_bytes(
            "/api/admin/business-cover-images",
            self.cover_gif(800, 450),
            "image/gif",
            self.admin_opener,
        )
        self.assertEqual(small_status, 201)
        self.assertTrue(
            (local_server.ROOT / small["image_url"].lstrip("/")).is_file()
        )

        non_wide_status, non_wide = self.request_bytes(
            "/api/admin/business-cover-images",
            self.cover_gif(1200, 800),
            "image/gif",
            self.admin_opener,
        )
        self.assertEqual(non_wide_status, 201)
        self.assertTrue(
            (local_server.ROOT / non_wide["image_url"].lstrip("/")).is_file()
        )

        upload_status, upload = self.request_bytes(
            "/api/admin/business-cover-images",
            self.cover_gif(),
            "image/gif",
            self.admin_opener,
        )
        self.assertEqual(upload_status, 201)
        self.assertTrue(upload["image_url"].endswith(".gif"))
        self.assertTrue((local_server.ROOT / upload["image_url"].lstrip("/")).is_file())

    def test_cover_dimension_parser_supports_jpeg_png_and_webp(self):
        width = 1200
        height = 675
        png_data = (
            b"\x89PNG\r\n\x1a\n"
            + b"\x00\x00\x00\x0dIHDR"
            + width.to_bytes(4, "big")
            + height.to_bytes(4, "big")
        )
        jpeg_data = (
            b"\xff\xd8\xff\xc0"
            + b"\x00\x11\x08"
            + height.to_bytes(2, "big")
            + width.to_bytes(2, "big")
            + b"\x03\x01\x11\x00\x02\x11\x00\x03\x11\x00"
        )
        webp_data = (
            b"RIFF"
            + (22).to_bytes(4, "little")
            + b"WEBPVP8X"
            + (10).to_bytes(4, "little")
            + b"\x00\x00\x00\x00"
            + (width - 1).to_bytes(3, "little")
            + (height - 1).to_bytes(3, "little")
        )

        self.assertEqual(local_server.image_dimensions(png_data, ".png"), (width, height))
        self.assertEqual(local_server.image_dimensions(jpeg_data, ".jpg"), (width, height))
        self.assertEqual(local_server.image_dimensions(webp_data, ".webp"), (width, height))

    def test_business_gallery_upload_requires_admin_and_rejects_more_than_ten_photos(self):
        unauthorized_status, _ = self.request_bytes(
            "/api/admin/business-images",
            b"\x89PNG\r\n\x1a\nimage",
            "image/png",
        )
        self.assertEqual(unauthorized_status, 401)
        self.assertEqual(self.login_admin()[0], 200)
        _, created_category = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "Servicios", "image_url": "https://example.test/servicios.jpg"},
            self.admin_opener,
        )
        _, created_client = self.request(
            "/api/admin/clients",
            "POST",
            {
                "full_name": "Comerciante Local",
                "email": "limite@example.test",
                "password": "clave123",
                "plan_id": "esencial",
                "payment_method": "virtual",
            },
            self.admin_opener,
        )
        _, cover_upload = self.request_bytes(
            "/api/admin/business-cover-images",
            self.cover_gif(),
            "image/gif",
            self.admin_opener,
        )
        status, data = self.request(
            "/api/admin/publications",
            "POST",
            {
                "owner_id": created_client["client"]["id"],
                "category_id": created_category["category"]["id"],
                "name": "Local con demasiadas fotos",
                "cover_image_url": cover_upload["image_url"],
                "latitude": -36.14,
                "longitude": -71.82,
                "photos": ["/uploads/businesses/{}.png".format(index) for index in range(11)],
            },
            self.admin_opener,
        )
        self.assertEqual(status, 400)
        self.assertIn("máximo de 10", data["error"])

    def test_category_image_upload_requires_admin_and_valid_image_content(self):
        unauthorized_status, _ = self.request_bytes(
            "/api/admin/category-images",
            b"\x89PNG\r\n\x1a\nimage",
            "image/png",
        )
        self.assertEqual(unauthorized_status, 401)
        self.assertEqual(self.login_admin()[0], 200)
        invalid_status, invalid = self.request_bytes(
            "/api/admin/category-images",
            b"not an image",
            "image/png",
            self.admin_opener,
        )
        self.assertEqual(invalid_status, 400)
        self.assertIn("formato de imagen", invalid["error"])

    def test_publisher_cannot_create_categories_or_move_global_map(self):
        status, _ = self.request(
            "/api/session",
            "POST",
            {"email": "publisher@example.test", "password": "publisher-password-local-123"},
            self.publisher_opener,
        )
        self.assertEqual(status, 200)
        category_status, _ = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "No autorizada", "image_url": "https://example.test/image.jpg"},
            self.publisher_opener,
        )
        map_status, _ = self.request(
            "/api/admin/map",
            "PUT",
            {"latitude": -36, "longitude": -71},
            self.publisher_opener,
        )
        self.assertEqual(category_status, 403)
        self.assertEqual(map_status, 403)

    def test_admin_can_add_publisher_client_and_review_directory(self):
        self.assertEqual(self.login_admin()[0], 200)
        status, created = self.request(
            "/api/admin/clients",
            "POST",
            {
                "full_name": "Comerciante Local",
                "email": "comerciante@example.test",
                "phone": "+56912345678",
                "password": "clave123",
                "plan_id": "esencial",
                "payment_method": "cash",
            },
            self.admin_opener,
        )
        self.assertEqual(status, 201)
        self.assertEqual(created["client"]["email"], "comerciante@example.test")
        self.assertEqual(created["client"]["payment_method"], "cash")
        status, data = self.request("/api/admin/clients", opener=self.admin_opener)
        self.assertEqual(status, 200)
        self.assertIn(
            "comerciante@example.test",
            [client["email"] for client in data["clients"]],
        )
        saved_client = next(client for client in data["clients"] if client["email"] == "comerciante@example.test")
        self.assertEqual(saved_client["plan_id"], "esencial")
        self.assertEqual(saved_client["plan_name"], "1 negocio")
        self.assertEqual(saved_client["payment_method"], "cash")
        self.assertTrue(any(plan["id"] == "esencial" for plan in data["plans"]))

    def test_publisher_must_pay_before_publication_and_submission_needs_review(self):
        self.assertEqual(self.login_admin()[0], 200)
        _, created_category = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "Servicios", "image_url": "https://example.test/servicios.jpg"},
            self.admin_opener,
        )
        _, created_client = self.request(
            "/api/admin/clients",
            "POST",
            {
                "full_name": "Dueña de local",
                "email": "duena@example.test",
                "password": "clave123",
                "plan_id": "esencial",
                "payment_method": "virtual",
            },
            self.admin_opener,
        )
        client_id = created_client["client"]["id"]
        login_status, _ = self.request(
            "/api/session",
            "POST",
            {"email": "duena@example.test", "password": "clave123"},
            self.publisher_opener,
        )
        self.assertEqual(login_status, 200)
        _, cover_upload = self.request_bytes(
            "/api/account/business-cover-images",
            self.cover_gif(),
            "image/gif",
            self.publisher_opener,
        )
        profile_status, _ = self.request(
            "/api/account",
            "PUT",
            {
                "full_name": "Dueña actualizada",
                "email": "duena@example.test",
                "phone": "+56912345678",
            },
            self.publisher_opener,
        )
        self.assertEqual(profile_status, 200)

        payload = {
            "category_id": created_category["category"]["id"],
            "name": "Café de Parral",
            "description": "Café local.",
            "address": "Plaza principal",
            "latitude": -36.14,
            "longitude": -71.82,
            "photos": [],
            "social_links": {},
            "cover_image_url": cover_upload["image_url"],
        }
        account_status, account = self.request("/api/account", opener=self.publisher_opener)
        self.assertEqual(account_status, 200)
        self.assertFalse(account["is_paid"])
        self.assertFalse(account["can_publish"])
        unpaid_status, unpaid_response = self.request(
            "/api/account/publications",
            "POST",
            {
                "category_id": created_category["category"]["id"],
                "name": "Café de Parral",
                "cover_image_url": cover_upload["image_url"],
                "latitude": -36.14,
                "longitude": -71.82,
            },
            self.publisher_opener,
        )
        self.assertEqual(unpaid_status, 409)
        self.assertIn("pago", unpaid_response["error"])
        self.assertEqual(self.record_payment(client_id)[0], 201)
        account_status, account = self.request("/api/account", opener=self.publisher_opener)
        self.assertEqual(account_status, 200)
        self.assertTrue(account["is_paid"])
        self.assertTrue(account["can_publish"])
        upload_status, upload = self.request_bytes(
            "/api/account/business-images",
            self.png_image(),
            "image/png",
            self.publisher_opener,
        )
        self.assertEqual(upload_status, 201)
        payload["photos"] = [upload["image_url"]]
        create_status, created = self.request(
            "/api/account/publications",
            "POST",
            payload,
            self.publisher_opener,
        )
        self.assertEqual(create_status, 201)
        publication_id = created["publication"]["id"]
        self.assertEqual(created["publication"]["status"], "pending_review")
        account_status, account = self.request("/api/account", opener=self.publisher_opener)
        self.assertEqual(account_status, 200)
        self.assertTrue(account["is_paid"])
        self.assertFalse(account["can_publish"])
        activate_status, _ = self.request(
            "/api/admin/publications/{}".format(publication_id),
            "PUT",
            {"status": "active"},
            self.admin_opener,
        )
        self.assertEqual(activate_status, 200)
        update_status, updated = self.request(
            "/api/account/publications/{}".format(publication_id),
            "PUT",
            {**payload, "name": "Café actualizado"},
            self.publisher_opener,
        )
        self.assertEqual(update_status, 200)
        self.assertEqual(updated["status"], "pending_review")
        self.assertEqual(self.request("/api/portal")[1]["shops"], [])

        other_registration = {
            "full_name": "Otro comerciante",
            "email": "otro-dueno@example.test",
            "password": "clave123",
            "plan_id": "esencial",
        }
        self.assertEqual(self.request("/api/register", "POST", other_registration)[0], 201)
        other_opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": other_registration["email"], "password": other_registration["password"]},
                other_opener,
            )[0],
            200,
        )
        unauthorized_delete, _ = self.request(
            "/api/account/publications/{}".format(publication_id),
            "DELETE",
            opener=other_opener,
        )
        self.assertEqual(unauthorized_delete, 404)

        delete_status, deleted = self.request(
            "/api/account/publications/{}".format(publication_id),
            "DELETE",
            opener=self.publisher_opener,
        )
        self.assertEqual(delete_status, 200)
        self.assertTrue(deleted["deleted"])
        with local_server.connect_database() as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT id FROM businesses WHERE id = ?", (publication_id,)
                ).fetchone()
            )
            connection.execute(
                "UPDATE payments SET paid_at = ? WHERE owner_id = ?",
                ((date.today() - timedelta(days=40)).isoformat(), client_id),
            )
        account_status, account = self.request("/api/account", opener=self.publisher_opener)
        self.assertEqual(account_status, 200)
        self.assertFalse(account["is_paid"])
        self.assertFalse(account["can_publish"])
        expired_create_status, _ = self.request(
            "/api/account/publications",
            "POST",
            payload,
            self.publisher_opener,
        )
        self.assertEqual(expired_create_status, 409)

        self.assertEqual(self.record_payment(client_id)[0], 201)
        account_status, account = self.request("/api/account", opener=self.publisher_opener)
        self.assertTrue(account["can_publish"])
        replacement_status, replacement = self.request(
            "/api/account/publications",
            "POST",
            payload,
            self.publisher_opener,
        )
        self.assertEqual(replacement_status, 201)
        self.assertNotEqual(replacement["publication"]["id"], publication_id)

    def test_paid_two_business_plan_allows_two_publications_but_not_three(self):
        self.assertEqual(self.login_admin()[0], 200)
        _, created_category = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "Servicios", "image_url": "https://example.test/servicios.jpg"},
            self.admin_opener,
        )
        registration = {
            "full_name": "Comerciante Dos",
            "email": "dos@example.test",
            "password": "clave123",
            "plan_id": "destacado",
        }
        self.assertEqual(self.request("/api/register", "POST", registration)[0], 201)
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": registration["email"], "password": registration["password"]},
                self.publisher_opener,
            )[0],
            200,
        )
        account_status, account = self.request("/api/account", opener=self.publisher_opener)
        self.assertEqual(account_status, 200)
        self.assertEqual(account["business_limit"], 2)
        self.assertEqual(self.record_payment(account["client"]["id"])[0], 201)
        _, cover = self.request_bytes(
            "/api/account/business-cover-images",
            self.cover_gif(),
            "image/gif",
            self.publisher_opener,
        )

        for index in range(2):
            status, response = self.request(
                "/api/account/publications",
                "POST",
                {
                    "category_id": created_category["category"]["id"],
                    "name": "Negocio {}".format(index + 1),
                    "cover_image_url": cover["image_url"],
                    "latitude": -36.14,
                    "longitude": -71.82,
                },
                self.publisher_opener,
            )
            self.assertEqual(status, 201)
            self.assertEqual(response["publication"]["status"], "pending_review")

        third_status, third = self.request(
            "/api/account/publications",
            "POST",
            {
                "category_id": created_category["category"]["id"],
                "name": "Negocio 3",
                "cover_image_url": cover["image_url"],
                "latitude": -36.14,
                "longitude": -71.82,
            },
            self.publisher_opener,
        )
        self.assertEqual(third_status, 409)
        self.assertIn("hasta 2", third["error"])

    def test_expired_membership_hides_and_suspends_business_until_renewal(self):
        self.assertEqual(self.login_admin()[0], 200)
        _, created_category = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "Servicios", "image_url": "https://example.test/servicios.jpg"},
            self.admin_opener,
        )
        _, created_client = self.request(
            "/api/admin/clients",
            "POST",
            {
                "full_name": "Cliente con vencimiento",
                "email": "vencimiento@example.test",
                "password": "clave123",
                "plan_id": "esencial",
                "payment_method": "cash",
            },
            self.admin_opener,
        )
        _, cover = self.request_bytes(
            "/api/admin/business-cover-images",
            self.cover_gif(),
            "image/gif",
            self.admin_opener,
        )
        _, publication = self.request(
            "/api/admin/publications",
            "POST",
            {
                "owner_id": created_client["client"]["id"],
                "category_id": created_category["category"]["id"],
                "name": "Local vigente",
                "cover_image_url": cover["image_url"],
                "latitude": -36.14,
                "longitude": -71.82,
            },
            self.admin_opener,
        )
        business_id = publication["publication"]["id"]
        self.assertEqual(self.record_payment(created_client["client"]["id"])[0], 201)
        self.assertEqual(
            self.request(
                "/api/admin/publications/{}".format(business_id),
                "PUT",
                {"status": "active"},
                self.admin_opener,
            )[0],
            200,
        )
        expired_paid_at = (date.today() - timedelta(days=60)).isoformat() + "T00:00:00"
        with local_server.connect_database() as connection:
            connection.execute(
                "UPDATE payments SET paid_at = ? WHERE owner_id = ?",
                (expired_paid_at, created_client["client"]["id"]),
            )

        self.assertEqual(self.request("/api/portal")[1]["shops"], [])
        with local_server.connect_database() as connection:
            suspended = connection.execute(
                "SELECT status, suspension_reason FROM businesses WHERE id = ?",
                (business_id,),
            ).fetchone()
        self.assertEqual(suspended["status"], "suspended")
        self.assertEqual(suspended["suspension_reason"], "plan_expired")

        self.assertEqual(self.record_payment(created_client["client"]["id"])[0], 201)
        self.assertEqual(len(self.request("/api/portal")[1]["shops"]), 1)

    def test_admin_can_review_publication_and_publish_it(self):
        self.assertEqual(self.login_admin()[0], 200)
        _, created_category = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "Servicios", "image_url": "https://example.test/servicios.jpg"},
            self.admin_opener,
        )
        _, created_client = self.request(
            "/api/admin/clients",
            "POST",
            {
                "full_name": "Dueña de local",
                "email": "duena@example.test",
                "password": "clave123",
                "plan_id": "destacado",
                "payment_method": "virtual",
            },
            self.admin_opener,
        )
        publication_id = str(uuid.uuid4())
        with local_server.connect_database() as connection:
            connection.execute(
                """
                INSERT INTO businesses (
                  id, owner_id, category_id, name, slug, latitude, longitude, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending_review')
                """,
                (
                    publication_id,
                    created_client["client"]["id"],
                    created_category["category"]["id"],
                    "Taller del Barrio",
                    "taller-del-barrio",
                    -36.14,
                    -71.82,
                ),
            )
        status, data = self.request("/api/admin/publications", opener=self.admin_opener)
        self.assertEqual(status, 200)
        self.assertEqual(data["publications"][0]["status"], "pending_review")
        self.assertEqual(self.record_payment(created_client["client"]["id"])[0], 201)
        update_status, updated = self.request(
            "/api/admin/publications/{}".format(publication_id),
            "PUT",
            {"status": "active"},
            self.admin_opener,
        )
        self.assertEqual(update_status, 200)
        self.assertEqual(updated["status"], "active")

    def test_admin_can_create_only_one_unarchived_publication_per_client(self):
        self.assertEqual(self.login_admin()[0], 200)
        _, created_category = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "Servicios", "image_url": "https://example.test/servicios.jpg"},
            self.admin_opener,
        )
        _, created_client = self.request(
            "/api/admin/clients",
            "POST",
            {
                "full_name": "Dueña de local",
                "email": "duena@example.test",
                "password": "clave123",
                "plan_id": "esencial",
                "payment_method": "virtual",
            },
            self.admin_opener,
        )
        publication_payload = {
            "owner_id": created_client["client"]["id"],
            "category_id": created_category["category"]["id"],
            "name": "Café del Valle",
            "description": "Café y pastelería local.",
            "address": "Plaza de Parral 123",
            "phone": "+56912345678",
            "latitude": -36.14,
            "longitude": -71.82,
        }
        _, cover_upload = self.request_bytes(
            "/api/admin/business-cover-images",
            self.cover_gif(),
            "image/gif",
            self.admin_opener,
        )
        publication_payload["cover_image_url"] = cover_upload["image_url"]

        first_status, first = self.request(
            "/api/admin/publications",
            "POST",
            publication_payload,
            self.admin_opener,
        )
        second_status, second = self.request(
            "/api/admin/publications",
            "POST",
            publication_payload,
            self.admin_opener,
        )

        self.assertEqual(first_status, 201)
        self.assertEqual(second_status, 409)
        self.assertIn("permite hasta 1", second["error"])
        self.assertEqual(first["publication"]["status"], "draft")

        list_status, data = self.request("/api/admin/publications", opener=self.admin_opener)
        self.assertEqual(list_status, 200)
        saved = next(
            publication for publication in data["publications"]
            if publication["id"] == first["publication"]["id"]
        )
        self.assertEqual(saved["description"], "Café y pastelería local.")
        self.assertEqual(saved["category"], "Servicios")
        self.assertEqual(saved["owner_name"], "Dueña de local")
        self.assertEqual(saved["latitude"], -36.14)
        self.assertEqual(len(data["publications"]), 1)
        self.assertEqual(self.request("/api/portal")[1]["shops"], [])
        self.assertFalse(saved["owner_is_paid"])
        unpaid_publish_status, unpaid_response = self.request(
            "/api/admin/publications/{}".format(first["publication"]["id"]),
            "PUT",
            {"status": "active"},
            self.admin_opener,
        )
        self.assertEqual(unpaid_publish_status, 409)
        self.assertIn("no está pagado", unpaid_response["error"])
        self.assertEqual(self.record_payment(created_client["client"]["id"])[0], 201)
        publish_status, published = self.request(
            "/api/admin/publications/{}".format(first["publication"]["id"]),
            "PUT",
            {"status": "active"},
            self.admin_opener,
        )
        self.assertEqual(publish_status, 200)
        self.assertEqual(published["status"], "active")
        self.assertEqual(len(self.request("/api/portal")[1]["shops"]), 1)
        delete_status, deleted = self.request(
            "/api/admin/publications/{}".format(first["publication"]["id"]),
            "DELETE",
            opener=self.admin_opener,
        )
        self.assertEqual(delete_status, 200)
        self.assertTrue(deleted["deleted"])
        with local_server.connect_database() as connection:
            self.assertIsNone(
                connection.execute(
                    "SELECT id FROM businesses WHERE id = ?",
                    (first["publication"]["id"],),
                ).fetchone()
            )
        reused_status, reused = self.request(
            "/api/admin/publications",
            "POST",
            publication_payload,
            self.admin_opener,
        )
        self.assertEqual(reused_status, 201)
        self.assertEqual(reused["publication"]["status"], "draft")

    def test_publication_creation_requires_admin_and_valid_coordinates(self):
        payload = {
            "owner_id": str(uuid.uuid4()),
            "category_id": "servicios",
            "name": "Local sin ubicación",
            "latitude": 100,
            "longitude": 0,
        }
        unauthorized_status, _ = self.request(
            "/api/admin/publications",
            "POST",
            payload,
        )
        self.assertEqual(unauthorized_status, 401)
        self.assertEqual(self.login_admin()[0], 200)
        _, cover_upload = self.request_bytes(
            "/api/admin/business-cover-images",
            self.cover_gif(),
            "image/gif",
            self.admin_opener,
        )
        payload["cover_image_url"] = cover_upload["image_url"]
        invalid_status, invalid = self.request(
            "/api/admin/publications",
            "POST",
            payload,
            self.admin_opener,
        )
        self.assertEqual(invalid_status, 400)
        self.assertIn("coordenadas válidas", invalid["error"])

    def test_admin_can_save_incomplete_draft_and_must_complete_it_before_publishing(self):
        self.assertEqual(self.login_admin()[0], 200)
        _, created_category = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "Servicios", "image_url": "https://example.test/servicios.jpg"},
            self.admin_opener,
        )
        with local_server.connect_database() as connection:
            owner_id = connection.execute(
                "SELECT id FROM users WHERE email = ?",
                ("admin@example.test",),
            ).fetchone()["id"]
        payload = {
            "owner_id": owner_id,
            "category_id": created_category["category"]["id"],
            "name": "Borrador incompleto",
            "cover_image_url": "",
            "latitude": None,
            "longitude": None,
        }

        create_status, created = self.request(
            "/api/admin/publications",
            "POST",
            payload,
            self.admin_opener,
        )

        self.assertEqual(create_status, 201, created)
        self.assertEqual(created["publication"]["status"], "draft")
        incomplete_publish_status, incomplete_publish = self.request(
            "/api/admin/publications/{}".format(created["publication"]["id"]),
            "PUT",
            {"status": "active"},
            self.admin_opener,
        )
        self.assertEqual(incomplete_publish_status, 400)
        self.assertIn("portada y la ubicación", incomplete_publish["error"])

        _, cover_upload = self.request_bytes(
            "/api/admin/business-cover-images",
            self.cover_gif(),
            "image/gif",
            self.admin_opener,
        )
        payload.update(
            {
                "category_id": created_category["category"]["id"],
                "name": "Borrador incompleto",
                "description": "",
                "address": "",
                "phone": "",
                "email": "",
                "whatsapp_phone": "",
                "logo_url": "",
                "cover_image_url": cover_upload["image_url"],
                "latitude": -36.14,
                "longitude": -71.82,
                "photos": [],
                "social_links": {},
            }
        )
        update_status, updated = self.request(
            "/api/admin/publications/{}".format(created["publication"]["id"]),
            "PUT",
            payload,
            self.admin_opener,
        )
        self.assertEqual(update_status, 200)
        self.assertEqual(updated["status"], "draft")
        publish_status, published = self.request(
            "/api/admin/publications/{}".format(created["publication"]["id"]),
            "PUT",
            {"status": "active"},
            self.admin_opener,
        )
        self.assertEqual(publish_status, 200)
        self.assertEqual(published["status"], "active")

    def test_existing_database_migration_allows_missing_draft_coordinates(self):
        legacy_database = Path(self.temporary_directory.name) / "legacy.sqlite"
        legacy_schema = init_local_db.SCHEMA_PATH.read_text(encoding="utf-8")
        legacy_schema = legacy_schema.replace(
            "latitude REAL CHECK",
            "latitude REAL NOT NULL CHECK",
            1,
        ).replace(
            "longitude REAL CHECK",
            "longitude REAL NOT NULL CHECK",
            1,
        )
        with closing(sqlite3.connect(legacy_database)) as connection, connection:
            connection.executescript(legacy_schema)
            connection.execute(
                "INSERT INTO users (id, email) VALUES ('legacy-owner', 'legacy@example.test')"
            )
            connection.execute(
                "INSERT INTO user_roles (user_id, role) VALUES ('legacy-owner', 'publisher')"
            )
            connection.execute(
                "INSERT INTO categories (id, name) VALUES ('legacy-category', 'Legada')"
            )
            connection.execute(
                """
                INSERT INTO businesses (
                  id, owner_id, category_id, name, slug, latitude, longitude
                )
                VALUES ('legacy-business', 'legacy-owner', 'legacy-category', 'Local legado',
                        'local-legado', -36.14, -71.82)
                """
            )
            connection.execute(
                "CREATE TABLE migration_child (business_id TEXT REFERENCES businesses(id))"
            )
            connection.execute(
                "INSERT INTO migration_child (business_id) VALUES ('legacy-business')"
            )

        with patch.object(init_local_db, "DATABASE_PATH", legacy_database), patch.object(
            local_server,
            "DATABASE_PATH",
            legacy_database,
        ):
            init_local_db.initialize_database()

        with closing(sqlite3.connect(legacy_database)) as connection:
            columns = {
                row[1]: row
                for row in connection.execute("PRAGMA table_info(businesses)").fetchall()
            }
            self.assertEqual(columns["latitude"][3], 0)
            self.assertEqual(columns["longitude"][3], 0)
            self.assertEqual(
                connection.execute(
                    "SELECT name, latitude, longitude FROM businesses WHERE id = 'legacy-business'"
                ).fetchone(),
                ("Local legado", -36.14, -71.82),
            )
            self.assertEqual(
                connection.execute("SELECT business_id FROM migration_child").fetchone(),
                ("legacy-business",),
            )
            self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertIsNotNone(
                connection.execute(
                    "SELECT name FROM sqlite_master WHERE name = 'businesses_coordinates_idx'"
                ).fetchone()
            )

    def test_published_business_coordinates_are_returned_for_map_markers(self):
        self.assertEqual(self.login_admin()[0], 200)
        _, created_category = self.request(
            "/api/admin/categories",
            "POST",
            {"name": "Servicios", "image_url": "https://example.test/servicios.jpg"},
            self.admin_opener,
        )
        business_id = str(uuid.uuid4())
        with local_server.connect_database() as connection:
            owner_id = connection.execute(
                "SELECT id FROM users WHERE email = ?",
                ("admin@example.test",),
            ).fetchone()["id"]
            connection.execute(
                """
                INSERT INTO businesses (
                  id, owner_id, category_id, name, slug, latitude, longitude, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'active')
                """,
                (
                    business_id,
                    owner_id,
                    created_category["category"]["id"],
                    "Taller del Barrio",
                    "taller-del-barrio",
                    -36.14,
                    -71.82,
                ),
            )
        status, portal = self.request("/api/portal")
        self.assertEqual(status, 200)
        self.assertEqual(portal["shops"][0]["id"], business_id)
        self.assertEqual(portal["shops"][0]["coordinates"], [-71.82, -36.14])

    def test_admin_can_review_payment_records_without_creating_a_charge(self):
        self.assertEqual(self.login_admin()[0], 200)
        _, created_client = self.request(
            "/api/admin/clients",
            "POST",
            {
                "full_name": "Pagador Local",
                "email": "pagador@example.test",
                "password": "clave123",
                "plan_id": "esencial",
                "payment_method": "virtual",
            },
            self.admin_opener,
        )
        with local_server.connect_database() as connection:
            connection.execute(
                """
                INSERT INTO payments (id, owner_id, amount_clp, status)
                VALUES (?, ?, ?, 'approved')
                """,
                (str(uuid.uuid4()), created_client["client"]["id"], 10000),
            )
        status, data = self.request("/api/admin/payments", opener=self.admin_opener)
        self.assertEqual(status, 200)
        self.assertEqual(data["payments"][0]["amount_clp"], 10000)
        self.assertEqual(data["payments"][0]["status"], "approved")

    def test_admin_map_update_is_saved_and_invalid_coordinates_are_rejected(self):
        self.assertEqual(self.login_admin()[0], 200)
        status, data = self.request(
            "/api/admin/map",
            "PUT",
            {"latitude": -36.12, "longitude": -71.8},
            self.admin_opener,
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["mapReference"]["latitude"], -36.12)
        invalid_status, _ = self.request(
            "/api/admin/map",
            "PUT",
            {"latitude": 100, "longitude": 0},
            self.admin_opener,
        )
        self.assertEqual(invalid_status, 400)

    def test_business_reviews_require_a_session_and_only_owner_or_admin_can_delete(self):
        business_id = self.create_story_business(assign_membership=False)
        reviewer_id = str(uuid.uuid4())
        with local_server.connect_database() as connection:
            connection.execute(
                """
                INSERT INTO users (id, email, full_name, password_hash)
                VALUES (?, ?, ?, ?)
                """,
                (
                    reviewer_id,
                    "reviewer@example.test",
                    "Cliente registrado",
                    local_server.encode_password("review12"),
                ),
            )
            connection.execute(
                "INSERT INTO user_roles (user_id, role) VALUES (?, 'customer')",
                (reviewer_id,),
            )

        reviews_path = "/api/businesses/{}/reviews".format(business_id)
        self.assertEqual(
            self.request(reviews_path, "POST", {"rating": 5, "comment": "Excelente"})[0],
            401,
        )
        guest_status, guest_reviews = self.request(reviews_path)
        self.assertEqual(guest_status, 200)
        self.assertFalse(guest_reviews["canReview"])
        self.assertEqual(guest_reviews["reviews"], [])

        reviewer_opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": "reviewer@example.test", "password": "review12"},
                reviewer_opener,
            )[0],
            200,
        )
        smtp_settings = {
            "host": "smtp.example.test",
            "port": 587,
            "username": "noreply@example.test",
            "password": "test-smtp-password",
            "sender": "noreply@example.test",
            "public_url": self.base_url,
        }
        with patch.object(
            local_server,
            "password_reset_email_settings",
            return_value=smtp_settings,
        ), patch.object(local_server, "send_business_review_notification_email") as send_email:
            create_status, created = self.request(
                reviews_path,
                "POST",
                {"rating": 4, "comment": "Muy buena atención"},
                reviewer_opener,
            )
            update_status, updated = self.request(
                reviews_path,
                "POST",
                {"rating": 2, "comment": "Actualizo mi experiencia"},
                reviewer_opener,
            )
        self.assertEqual(create_status, 201)
        self.assertTrue(created["notification_sent"])
        self.assertEqual(update_status, 200)
        self.assertEqual(updated["review"]["id"], created["review"]["id"])
        self.assertEqual(updated["rating"], 2)
        self.assertEqual(updated["reviewCount"], 1)
        self.assertEqual(send_email.call_count, 2)
        self.assertEqual(send_email.call_args.args[0], "publisher@example.test")
        self.assertEqual(send_email.call_args.args[1], "Local de prueba")

        reviewer_status, reviewer_reviews = self.request(reviews_path, opener=reviewer_opener)
        self.assertEqual(reviewer_status, 200)
        self.assertFalse(reviewer_reviews["reviews"][0]["canDelete"])
        review_id = created["review"]["id"]
        delete_path = "{}/{}".format(reviews_path, review_id)
        self.assertEqual(
            self.request(delete_path, "DELETE", opener=reviewer_opener)[0],
            403,
        )

        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {
                    "email": "publisher@example.test",
                    "password": "publisher-password-local-123",
                },
                self.publisher_opener,
            )[0],
            200,
        )
        owner_status, owner_reviews = self.request(reviews_path, opener=self.publisher_opener)
        self.assertEqual(owner_status, 200)
        self.assertTrue(owner_reviews["reviews"][0]["canDelete"])
        owner_delete_status, owner_delete = self.request(
            delete_path,
            "DELETE",
            opener=self.publisher_opener,
        )
        self.assertEqual(owner_delete_status, 200)
        self.assertEqual(owner_delete["reviewCount"], 0)
        self.assertEqual(owner_delete["rating"], 0)

        new_review_status, new_review = self.request(
            reviews_path,
            "POST",
            {"rating": 5, "comment": ""},
            reviewer_opener,
        )
        self.assertEqual(new_review_status, 201)
        self.assertEqual(self.login_admin()[0], 200)
        admin_delete_status, admin_delete = self.request(
            "{}/{}".format(reviews_path, new_review["review"]["id"]),
            "DELETE",
            opener=self.admin_opener,
        )
        self.assertEqual(admin_delete_status, 200)
        self.assertEqual(admin_delete["reviewCount"], 0)

    def test_business_review_rejects_out_of_range_stars_and_long_comments(self):
        business_id = self.create_story_business(assign_membership=False)
        reviewer_id = str(uuid.uuid4())
        with local_server.connect_database() as connection:
            connection.execute(
                """
                INSERT INTO users (id, email, full_name, password_hash)
                VALUES (?, ?, ?, ?)
                """,
                (
                    reviewer_id,
                    "reviewer@example.test",
                    "Cliente registrado",
                    local_server.encode_password("review12"),
                ),
            )
            connection.execute(
                "INSERT INTO user_roles (user_id, role) VALUES (?, 'customer')",
                (reviewer_id,),
            )
        reviewer_opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {"email": "reviewer@example.test", "password": "review12"},
                reviewer_opener,
            )[0],
            200,
        )
        reviews_path = "/api/businesses/{}/reviews".format(business_id)
        invalid_rating_status, _ = self.request(
            reviews_path,
            "POST",
            {"rating": 6, "comment": "No válido"},
            reviewer_opener,
        )
        long_comment_status, _ = self.request(
            reviews_path,
            "POST",
            {"rating": 5, "comment": "x" * 1001},
            reviewer_opener,
        )
        self.assertEqual(invalid_rating_status, 400)
        self.assertEqual(long_comment_status, 400)

    def test_login_rejects_invalid_password(self):
        status, data = self.request(
            "/api/session",
            "POST",
            {"email": "admin@example.test", "password": "incorrect"},
        )
        self.assertEqual(status, 401)
        self.assertEqual(data["error"], "Correo o contraseña incorrectos.")

    def test_password_reset_is_generic_one_time_and_invalidates_sessions(self):
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {
                    "email": "publisher@example.test",
                    "password": "publisher-password-local-123",
                },
                self.publisher_opener,
            )[0],
            200,
        )
        smtp_environment = {
            "CIUDAD_SMTP_HOST": "smtp.example.test",
            "CIUDAD_SMTP_PORT": "587",
            "CIUDAD_SMTP_USERNAME": "noreply@example.test",
            "CIUDAD_SMTP_PASSWORD": "test-smtp-password",
            "CIUDAD_SMTP_FROM": "noreply@example.test",
            "CIUDAD_PUBLIC_URL": self.base_url,
        }
        with patch.dict(os.environ, smtp_environment), patch.object(
            local_server,
            "send_password_reset_email",
        ) as send_email:
            known_status, known_response = self.request(
                "/api/password-reset",
                "POST",
                {"email": "publisher@example.test"},
            )
            unknown_status, unknown_response = self.request(
                "/api/password-reset",
                "POST",
                {"email": "missing@example.test"},
            )
        self.assertEqual(known_status, 202)
        self.assertEqual(unknown_status, 202)
        self.assertEqual(known_response, unknown_response)
        self.assertIn("Si el correo corresponde", known_response["message"])
        send_email.assert_called_once()
        recipient, reset_url, _ = send_email.call_args.args
        self.assertEqual(recipient, "publisher@example.test")
        token = parse_qs(urlsplit(reset_url).query)["reset_token"][0]
        token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
        with local_server.connect_database() as connection:
            stored_token = connection.execute(
                """
                SELECT token_hash FROM password_reset_tokens
                WHERE user_id = (SELECT id FROM users WHERE email = ?)
                """,
                ("publisher@example.test",),
            ).fetchone()
        self.assertEqual(stored_token["token_hash"], token_hash)
        self.assertNotEqual(stored_token["token_hash"], token)

        for invalid_password in ("12345", "123456789"):
            invalid_status, invalid_response = self.request(
                "/api/password-reset/confirm",
                "POST",
                {"token": token, "password": invalid_password},
            )
            self.assertEqual(invalid_status, 400)
            self.assertIn("entre 6 y 8", invalid_response["error"])

        status, response = self.request(
            "/api/password-reset/confirm",
            "POST",
            {"token": token, "password": "clave123"},
        )
        self.assertEqual(status, 200)
        self.assertIn("Contraseña actualizada", response["message"])
        self.assertEqual(self.request("/api/session", opener=self.publisher_opener)[0], 401)
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {
                    "email": "publisher@example.test",
                    "password": "publisher-password-local-123",
                },
                self.publisher_opener,
            )[0],
            401,
        )
        self.assertEqual(
            self.request(
                "/api/session",
                "POST",
                {
                    "email": "publisher@example.test",
                    "password": "clave123",
                },
                self.publisher_opener,
            )[0],
            200,
        )
        replay_status, _ = self.request(
            "/api/password-reset/confirm",
            "POST",
            {"token": token, "password": "otra123"},
        )
        self.assertEqual(replay_status, 400)

    def test_password_reset_rejects_expired_tokens(self):
        expired_token = "expired-reset-token"
        token_hash = hashlib.sha256(expired_token.encode("ascii")).hexdigest()
        with local_server.connect_database() as connection:
            connection.execute(
                """
                INSERT INTO password_reset_tokens (token_hash, user_id, expires_at, created_at)
                SELECT ?, id, '2000-01-01T00:00:00+00:00', '1999-12-31T23:30:00+00:00'
                FROM users WHERE email = ?
                """,
                (token_hash, "publisher@example.test"),
            )
        status, response = self.request(
            "/api/password-reset/confirm",
            "POST",
            {"token": expired_token, "password": "clave123"},
        )
        self.assertEqual(status, 400)
        self.assertIn("expiró", response["error"])

    def test_password_reset_reports_missing_smtp_configuration(self):
        with patch.dict(
            os.environ,
            {
                "CIUDAD_SMTP_HOST": "",
                "CIUDAD_SMTP_USERNAME": "",
                "CIUDAD_SMTP_PASSWORD": "",
                "CIUDAD_SMTP_FROM": "",
            },
        ):
            status, response = self.request(
                "/api/password-reset",
                "POST",
                {"email": "publisher@example.test"},
            )
        self.assertEqual(status, 503)
        self.assertIn("no está configurada", response["error"])

    def test_password_reset_reports_smtp_failure_and_removes_unsent_token(self):
        smtp_environment = {
            "CIUDAD_SMTP_HOST": "smtp.example.test",
            "CIUDAD_SMTP_PORT": "587",
            "CIUDAD_SMTP_USERNAME": "noreply@example.test",
            "CIUDAD_SMTP_PASSWORD": "test-smtp-password",
            "CIUDAD_SMTP_FROM": "noreply@example.test",
            "CIUDAD_PUBLIC_URL": self.base_url,
        }
        with patch.dict(os.environ, smtp_environment), patch.object(
            local_server,
            "send_password_reset_email",
            side_effect=OSError("SMTP unavailable"),
        ):
            status, response = self.request(
                "/api/password-reset",
                "POST",
                {"email": "publisher@example.test"},
            )
        self.assertEqual(status, 503)
        self.assertIn("No se pudo enviar", response["error"])
        with local_server.connect_database() as connection:
            token_count = connection.execute(
                """
                SELECT COUNT(*) FROM password_reset_tokens
                WHERE user_id = (SELECT id FROM users WHERE email = ?)
                """,
                ("publisher@example.test",),
            ).fetchone()[0]
        self.assertEqual(token_count, 0)

    def test_google_oauth_registers_account_with_plan_and_allows_google_login(self):
        oauth_environment = {
            "CIUDAD_GOOGLE_CLIENT_ID": "test-client-id.apps.googleusercontent.com",
            "CIUDAD_GOOGLE_CLIENT_SECRET": "test-client-secret",
            "CIUDAD_PUBLIC_URL": self.base_url,
        }
        registration_draft = {
            "full_name": "Comerciante Google",
            "phone": "",
            "address": "Parral",
            "plan_id": "esencial",
            "featured_slots": "0",
            "superfeatured_banner_days": "0",
            "superfeatured_banner_title": "",
            "superfeatured_banner_brief": "",
            "superfeatured_banner_content_mode": "admin",
            "superfeatured_banner_target_url": "",
        }
        registration = {
            **registration_draft,
            "email": "google-publisher@example.test",
            "featured_slots": 0,
            "superfeatured_banner_days": 0,
        }

        with patch.dict(os.environ, oauth_environment):
            start_status, start_data = self.request(
                "/api/google/oauth/start",
                "POST",
                {"mode": "register", "registration_draft": registration_draft},
                self.publisher_opener,
            )
            self.assertEqual(start_status, 200)
            start_query = parse_qs(urlsplit(start_data["authorization_url"]).query)
            self.assertEqual(start_query["redirect_uri"], [
                self.base_url + "/api/google/oauth/callback"
            ])
            claims = {
                "sub": "google-subject-123",
                "email": registration["email"],
                "email_verified": True,
                "name": "Comerciante Google",
                "nonce": start_query["nonce"][0],
            }
            with patch.object(
                local_server,
                "exchange_google_code",
                return_value="verified-token",
            ), patch.object(
                local_server,
                "verify_google_id_token",
                return_value=claims,
            ):
                callback_request = urllib.request.Request(
                    self.base_url
                    + "/api/google/oauth/callback?"
                    + urlencode({"code": "authorization-code", "state": start_query["state"][0]})
                )
                callback_opener = urllib.request.build_opener(
                    urllib.request.HTTPCookieProcessor(self.publisher_cookie_jar),
                    NoRedirectHandler(),
                )
                with self.assertRaises(urllib.error.HTTPError) as callback_error:
                    callback_opener.open(callback_request)
                self.assertEqual(callback_error.exception.code, 303)
                self.assertIn(
                    "google_registration=1",
                    callback_error.exception.headers["Location"],
                )

            profile_status, profile = self.request(
                "/api/google/registration",
                opener=self.publisher_opener,
            )
            self.assertEqual(profile_status, 200)
            self.assertEqual(profile["email"], registration["email"])
            self.assertEqual(profile["registration_draft"], registration_draft)
            create_status, _ = self.request(
                "/api/register/google",
                "POST",
                registration,
                self.publisher_opener,
            )
            self.assertEqual(create_status, 201)
            session_status, session = self.request(
                "/api/session",
                opener=self.publisher_opener,
            )
            self.assertEqual(session_status, 200)
            self.assertIn("publisher", session["user"]["roles"])
            with local_server.connect_database() as connection:
                user = connection.execute(
                    "SELECT id, password_hash FROM users WHERE email = ?",
                    (registration["email"],),
                ).fetchone()
                plan = connection.execute(
                    "SELECT plan_id FROM client_plan_assignments WHERE client_id = ?",
                    (user["id"],),
                ).fetchone()
                google_identity = connection.execute(
                    "SELECT google_sub FROM google_identities WHERE user_id = ?",
                    (user["id"],),
                ).fetchone()
            self.assertIsNone(user["password_hash"])
            self.assertEqual(plan["plan_id"], "esencial")
            self.assertEqual(google_identity["google_sub"], "google-subject-123")

            self.request(
                "/api/session/logout",
                "POST",
                {},
                self.publisher_opener,
            )
            login_status, login_data = self.request(
                "/api/google/oauth/start",
                "POST",
                {"mode": "login"},
                self.publisher_opener,
            )
            self.assertEqual(login_status, 200)
            login_query = parse_qs(urlsplit(login_data["authorization_url"]).query)
            login_claims = {**claims, "nonce": login_query["nonce"][0]}
            with patch.object(
                local_server,
                "exchange_google_code",
                return_value="verified-token",
            ), patch.object(
                local_server,
                "verify_google_id_token",
                return_value=login_claims,
            ):
                callback_request = urllib.request.Request(
                    self.base_url
                    + "/api/google/oauth/callback?"
                    + urlencode({"code": "authorization-code", "state": login_query["state"][0]})
                )
                callback_opener = urllib.request.build_opener(
                    urllib.request.HTTPCookieProcessor(self.publisher_cookie_jar),
                    NoRedirectHandler(),
                )
                with self.assertRaises(urllib.error.HTTPError) as callback_error:
                    callback_opener.open(callback_request)
                self.assertEqual(callback_error.exception.code, 303)
                self.assertIn("google_login=1", callback_error.exception.headers["Location"])
            session_status, session = self.request(
                "/api/session",
                opener=self.publisher_opener,
            )
            self.assertEqual(session_status, 200)
            self.assertEqual(session["user"]["email"], registration["email"])

    def test_google_oauth_rejects_state_mismatch(self):
        oauth_environment = {
            "CIUDAD_GOOGLE_CLIENT_ID": "test-client-id.apps.googleusercontent.com",
            "CIUDAD_GOOGLE_CLIENT_SECRET": "test-client-secret",
            "CIUDAD_PUBLIC_URL": self.base_url,
        }
        with patch.dict(os.environ, oauth_environment):
            status, response = self.request(
                "/api/google/oauth/start",
                "POST",
                {"mode": "login"},
                self.publisher_opener,
            )
            self.assertEqual(status, 200)
            callback_request = urllib.request.Request(
                self.base_url + "/api/google/oauth/callback?code=authorization-code&state=wrong"
            )
            callback_opener = urllib.request.build_opener(
                urllib.request.HTTPCookieProcessor(self.publisher_cookie_jar),
                NoRedirectHandler(),
            )
            with self.assertRaises(urllib.error.HTTPError) as callback_error:
                callback_opener.open(callback_request)
            self.assertEqual(callback_error.exception.code, 303)
            self.assertIn(
                "google_error=invalid_state",
                callback_error.exception.headers["Location"],
            )

    def test_google_oauth_reports_missing_server_configuration(self):
        with patch.dict(
            os.environ,
            {"CIUDAD_GOOGLE_CLIENT_ID": "", "CIUDAD_GOOGLE_CLIENT_SECRET": ""},
        ):
            status, response = self.request(
                "/api/google/oauth/start",
                "POST",
                {"mode": "login"},
            )
        self.assertEqual(status, 503)
        self.assertIn("no está configurado", response["error"])

    def test_registration_accepts_only_passwords_between_six_and_eight_characters(self):
        base_registration = {
            "full_name": "Comerciante de prueba",
            "email": "password-length@example.test",
            "phone": "",
            "address": "",
            "plan_id": "esencial",
        }
        for invalid_password in ("12345", "123456789"):
            registration = {
                **base_registration,
                "email": "invalid-{}@example.test".format(len(invalid_password)),
                "password": invalid_password,
            }
            status, response = self.request("/api/register", "POST", registration)
            self.assertEqual(status, 400)
            self.assertIn("entre 6 y 8", response["error"])

        for accepted_password in ("123456", "12345678"):
            registration = {
                **base_registration,
                "email": "valid-{}@example.test".format(len(accepted_password)),
                "password": accepted_password,
            }
            status, _ = self.request("/api/register", "POST", registration)
            self.assertEqual(status, 201)


if __name__ == "__main__":
    unittest.main()
