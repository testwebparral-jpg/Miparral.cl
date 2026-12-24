import calendar
import hashlib
import hmac
import json
import math
import os
import re
import secrets
import smtplib
import sqlite3
import sys
import time
import unicodedata
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from html.parser import HTMLParser
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Lock, Thread
from urllib.parse import parse_qs, unquote, urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2 import id_token

from scripts import init_local_db
from scripts.media_processing import process_image_upload, process_motion_video


ROOT = Path(__file__).resolve().parent
DATABASE_PATH = init_local_db.DATABASE_PATH
SESSION_COOKIE = "ciudad_session"
SESSION_TTL = timedelta(hours=12)
GOOGLE_OAUTH_STATE_COOKIE = "ciudad_google_oauth_state"
GOOGLE_REGISTRATION_COOKIE = "ciudad_google_registration"
GOOGLE_OAUTH_TTL = timedelta(minutes=10)
PASSWORD_RESET_TTL = timedelta(minutes=30)
PASSWORD_ITERATIONS = 310_000
PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128
LOGIN_ATTEMPT_WINDOW = timedelta(minutes=15)
LOGIN_MAX_ATTEMPTS_PER_EMAIL_IP = 10
LOGIN_MAX_ATTEMPTS_PER_IP = 50
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAP_TYPES = {"satellite", "roadmap", "hybrid", "terrain"}
INDICATOR_CACHE_SECONDS = 6 * 60 * 60
MASCOT_FACT_CACHE_SECONDS = 24 * 60 * 60
MASCOT_FACT_RETRY_SECONDS = 15 * 60
MASCOT_FACT_MAX_SOURCE_BYTES = 1_000_000
MASCOT_MUNICIPAL_SOURCE_URL = "https://www.parral.cl/"
MASCOT_NOBEL_SOURCE_URL = "https://www.nobelprize.org/prizes/literature/1971/neruda/biographical/"
_indicator_cache = None
_indicator_cache_at = 0.0
_mascot_facts_cache = []
_mascot_facts_cache_at = 0.0
_mascot_facts_attempt_at = 0.0
_mascot_facts_checked_at = ""
_mascot_facts_index = 0
_mascot_facts_lock = Lock()
_membership_maintenance_lock = Lock()
_membership_smtp_warning_logged = False
MEMBERSHIP_REMINDER_DAYS = 5
MEMBERSHIP_MAINTENANCE_INTERVAL = 60 * 60
STORY_CLEANUP_INTERVAL = 60
FEATURED_EVENT_DURATIONS = {
    1: "24 horas",
    3: "3 días",
    5: "5 días",
    7: "1 semana",
    14: "2 semanas",
    30: "1 mes",
}
STORY_LIFETIME = timedelta(hours=24)
STORY_DAILY_LIMIT = 5
MOTION_MEDIA_MAX_ITEMS = 20
MOTION_MEDIA_MAX_BYTES = 20 * 1024 * 1024
SITE_POPUP_MAX_ITEMS = 5
SITE_POPUP_MAX_BYTES = 10 * 1024 * 1024
SUPERFEATURED_MAX_DURATION_DAYS = 3650
NEWS_SOURCE_URL = "https://www.parral.cl/"
NEWS_CACHE_SECONDS = 60 * 60
NEWS_RETRY_SECONDS = 5 * 60
NEWS_MAX_SOURCE_BYTES = 2_000_000
NEWS_MAX_ITEMS = 30
STORY_MEDIA_PATTERN = re.compile(
    r"^/uploads/stories/[a-f0-9]{32}\.(?:jpg|png|webp|gif|mp3|ogg|wav)$"
)
MOTION_MEDIA_FILE_PATTERN = re.compile(
    r"^/uploads/motion/[a-f0-9]{32}\.(?:gif|mp4|webm)$"
)
SITE_POPUP_FILE_PATTERN = re.compile(
    r"^/uploads/site-popups/[a-f0-9]{32}\.(?:jpg|png|webp|gif)$"
)
YOUTUBE_VIDEO_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{11}$")
_story_lock = Lock()
_story_cleanup_lock = Lock()
_news_lock = Lock()
_news_cache = []
_news_cache_at = 0.0
_news_attempt_at = 0.0
_news_checked_at = ""


def is_valid_new_password(password):
    return (
        isinstance(password, str)
        and PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH
    )


def parse_youtube_video_id(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 2048:
        raise ValueError("Ingresa un enlace válido de YouTube.")
    parsed = urlsplit(value.strip())
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("El enlace de YouTube debe usar HTTPS.")
    host = (parsed.hostname or "").lower()
    video_id = ""
    if host in {"youtu.be", "www.youtu.be"}:
        video_id = parsed.path.strip("/").split("/")[0]
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtube-nocookie.com", "www.youtube-nocookie.com"}:
        if parsed.path == "/watch":
            video_ids = parse_qs(parsed.query).get("v", [])
            video_id = video_ids[0] if video_ids else ""
        else:
            parts = parsed.path.strip("/").split("/")
            if len(parts) == 2 and parts[0] in {"embed", "shorts", "live"}:
                video_id = parts[1]
    if not YOUTUBE_VIDEO_ID_PATTERN.fullmatch(video_id):
        raise ValueError("El enlace debe apuntar a un video válido de YouTube.")
    return video_id


def map_motion_media(row):
    media_url = row["media_url"]
    media_type = row["media_type"]
    return {
        "id": row["id"],
        "type": media_type,
        "url": media_url,
        "thumbnailUrl": (
            "https://img.youtube.com/vi/{}/hqdefault.jpg".format(media_url)
            if media_type == "youtube"
            else image_thumbnail_url(media_url)
        ),
        "targetUrl": row["target_url"] if "target_url" in row.keys() else "",
        "title": row["title"],
        "createdAt": row["created_at"],
    }


def map_superfeatured_banner(row):
    return {
        "id": row["id"],
        "type": "gif",
        "url": row["image_url"],
        "thumbnailUrl": row["thumbnail_url"] or image_thumbnail_url(row["image_url"]),
        "targetUrl": row["target_url"],
        "title": row["title"],
        "createdAt": row["created_at"],
        "isSuperfeatured": True,
    }


def image_thumbnail_url(image_url):
    if not isinstance(image_url, str) or not re.fullmatch(
        r"/uploads/(?:categories|businesses|stories|motion|site-popups)/[a-f0-9]{32}\.(?:jpg|png|webp|gif|mp4|webm)",
        image_url,
    ):
        return ""
    thumbnail_url = image_url.rsplit(".", 1)[0] + ".thumb.webp"
    thumbnail_path = (ROOT / thumbnail_url.lstrip("/")).resolve()
    allowed_root = (ROOT / "uploads" / image_url.split("/")[2]).resolve()
    try:
        thumbnail_path.relative_to(allowed_root)
    except ValueError:
        return ""
    return thumbnail_url if thumbnail_path.is_file() else ""


def validate_motion_target_url(value):
    if not isinstance(value, str) or len(value) > 2048:
        raise ValueError("El enlace del GIF no es válido.")
    target_url = value.strip()
    if not target_url:
        return ""
    parsed = urlsplit(target_url)
    try:
        valid_port = parsed.port is None or 1 <= parsed.port <= 65535
    except ValueError:
        valid_port = False
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or not valid_port
    ):
        raise ValueError("El enlace del GIF debe ser una dirección HTTP o HTTPS válida.")
    return target_url


def store_image_upload(bucket, extension, image_data, thumbnail_data):
    media_directory = ROOT / "uploads" / bucket
    media_directory.mkdir(parents=True, exist_ok=True)
    media_id = uuid.uuid4().hex
    media_url = "/uploads/{}/{}{}".format(bucket, media_id, extension)
    thumbnail_url = "/uploads/{}/{}.thumb.webp".format(bucket, media_id)
    media_path = media_directory / "{}{}".format(media_id, extension)
    thumbnail_path = media_directory / "{}.thumb.webp".format(media_id)
    try:
        media_path.write_bytes(image_data)
        thumbnail_path.write_bytes(thumbnail_data)
    except OSError:
        if media_path.is_file():
            media_path.unlink()
        if thumbnail_path.is_file():
            thumbnail_path.unlink()
        raise
    return media_url, thumbnail_url


@contextmanager
def connect_database():
    connection = sqlite3.connect(DATABASE_PATH, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


class ParralNewsParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self.current = None
        self.card_depth = 0
        self.capture_tag = None
        self.capture_text = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if self.current is None and tag == "div" and "card" in attributes.get("class", "").split():
            self.current = {"title": "", "summary": ""}
            self.card_depth = 1
            return

        if self.current is None:
            return
        if tag == "div":
            self.card_depth += 1
        if tag == "h3" and not self.current["title"] and self.capture_tag is None:
            self.capture_tag = tag
            self.capture_text = []
        elif tag == "p" and self.current["title"] and not self.current["summary"] and self.capture_tag is None:
            self.capture_tag = tag
            self.capture_text = []

    def handle_data(self, data):
        if self.capture_tag:
            self.capture_text.append(data)

    def handle_endtag(self, tag):
        if self.current is None:
            return

        if tag == self.capture_tag:
            text = re.sub(r"\s+", " ", "".join(self.capture_text)).strip()
            self.current["title" if tag == "h3" else "summary"] = text
            self.capture_tag = None
            self.capture_text = []

        if tag == "div":
            self.card_depth -= 1
            if self.card_depth == 0:
                title = self.current["title"]
                summary = self.current["summary"]
                if title and summary:
                    self.items.append(
                        {
                            "text": summarize_parral_headline(title),
                            "sourceName": "Municipalidad de Parral",
                            "sourceUrl": MASCOT_MUNICIPAL_SOURCE_URL,
                        }
                    )
                self.current = None


class ParralMunicipalNewsParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self.current = None
        self.card_depth = 0
        self.news_section_depth = 0
        self.capture_tag = None
        self.capture_text = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if self.current is None:
            classes = attributes.get("class", "").split()
            if tag == "div" and "noticias" in classes:
                self.news_section_depth = 1
            elif self.news_section_depth and tag == "div" and "card" in classes:
                self.current = {"title": "", "body": "", "image": "", "link": ""}
                self.card_depth = 1
            elif self.news_section_depth and tag == "div":
                self.news_section_depth += 1
            return

        if tag == "div":
            self.card_depth += 1
        if tag == "img" and not self.current["image"]:
            self.current["image"] = attributes.get("src", "")
        elif tag == "a" and not self.current["link"]:
            self.current["link"] = attributes.get("href", "")
        elif tag == "h3" and not self.current["title"] and self.capture_tag is None:
            self.capture_tag = tag
            self.capture_text = []
        elif tag == "p" and not self.current["body"] and self.capture_tag is None:
            self.capture_tag = tag
            self.capture_text = []

    def handle_data(self, data):
        if self.capture_tag:
            self.capture_text.append(data)

    def handle_endtag(self, tag):
        if self.current is None:
            if tag == "div" and self.news_section_depth:
                self.news_section_depth -= 1
            return
        if tag == self.capture_tag:
            key = "title" if tag == "h3" else "body"
            self.current[key] = re.sub(r"\s+", " ", "".join(self.capture_text)).strip()
            self.capture_tag = None
            self.capture_text = []

        if tag == "div":
            self.card_depth -= 1
            if self.card_depth == 0:
                self._finish_card()

    def _finish_card(self):
        title = normalize_news_text(self.current["title"])
        body = normalize_news_text(self.current["body"])
        image_url = (
            urljoin(NEWS_SOURCE_URL, self.current["image"])
            if self.current["image"] else ""
        )
        source_url = urljoin(NEWS_SOURCE_URL, self.current["link"])
        if title and body:
            if image_url and not is_secure_allowed_url(
                image_url, {"parral.cl", "www.parral.cl"}
            ):
                image_url = ""
            if (
                not is_secure_allowed_url(
                    source_url,
                    {"parral.cl", "www.parral.cl", "facebook.com", "www.facebook.com"},
                )
            ):
                source_url = NEWS_SOURCE_URL
            news_id = hashlib.sha256(
                (title + "\0" + source_url).encode("utf-8")
            ).hexdigest()[:24]
            self.items.append(
                {
                    "id": news_id,
                    "title": title[:140],
                    "body": body[:10_000],
                    "imageUrl": image_url,
                    "sourceUrl": source_url,
                    "sourceName": "Municipalidad de Parral",
                    "createdAt": "",
                }
            )
        self.current = None


class HtmlTextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def summarize_parral_headline(title):
    headline = re.sub(r"\s+", " ", title).strip(" .:")
    headline = re.sub(r"\s+(?:en|de)\s+Parral$", "", headline, flags=re.IGNORECASE).strip()
    if headline.isupper():
        headline = headline.lower()
    if headline:
        headline = headline[0].lower() + headline[1:]
    return "En Parral: {}.".format(headline)


def interleave_facts_by_source(facts):
    facts_by_source = {}
    for fact in facts:
        facts_by_source.setdefault(fact["sourceName"], []).append(fact)

    source_names = list(facts_by_source)
    source_indexes = {source_name: 0 for source_name in source_names}
    interleaved = []
    while len(interleaved) < len(facts):
        for source_name in source_names:
            index = source_indexes[source_name]
            source_facts = facts_by_source[source_name]
            if index < len(source_facts):
                interleaved.append(source_facts[index])
                source_indexes[source_name] += 1
    return interleaved


def fetch_official_page(url, allowed_hosts, max_bytes=MASCOT_FACT_MAX_SOURCE_BYTES):
    request = Request(
        url,
        headers={
            "Accept": "text/html",
            "User-Agent": "CiudadInteractiva/1.0 (+https://www.parral.cl/)",
        },
    )
    with urlopen(request, timeout=4) as response:
        final_url = urlsplit(response.geturl())
        if final_url.scheme != "https" or final_url.hostname not in allowed_hosts:
            raise ValueError("La fuente oficial redirigió a un dominio no autorizado.")
        content = response.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise ValueError("La página oficial supera el tamaño permitido.")
    return content.decode("utf-8")


def fetch_parral_facts():
    facts = []
    failures = []

    try:
        municipal_html = fetch_official_page(
            MASCOT_MUNICIPAL_SOURCE_URL,
            {"www.parral.cl", "parral.cl"},
        )
        parser = ParralNewsParser()
        parser.feed(municipal_html)
        facts.extend(parser.items[:8])
        if not parser.items:
            failures.append("La página municipal no publicó noticias con contenido verificable.")
    except (OSError, UnicodeDecodeError, ValueError) as error:
        failures.append("Municipalidad de Parral: {}".format(error))

    try:
        nobel_html = fetch_official_page(
            MASCOT_NOBEL_SOURCE_URL,
            {"www.nobelprize.org"},
        )
        parser = HtmlTextParser()
        parser.feed(nobel_html)
        page_text = re.sub(r"\s+", " ", " ".join(parser.parts))
        if re.search(
            r"was born on 12 July, 1904, in the town of Parral in Chile",
            page_text,
            re.IGNORECASE,
        ):
            facts.append(
                {
                    "text": "Parral es la ciudad natal del poeta Pablo Neruda, nacido en 1904.",
                    "sourceName": "Nobel Prize",
                    "sourceUrl": MASCOT_NOBEL_SOURCE_URL,
                }
            )
        else:
            failures.append("Nobel Prize: no se pudo confirmar el dato biográfico de Parral.")
    except (OSError, UnicodeDecodeError, ValueError) as error:
        failures.append("Nobel Prize: {}".format(error))

    for failure in failures:
        sys.stderr.write("No se pudo actualizar una fuente del personaje: %s\n" % failure)
    if not facts:
        raise ValueError("Ninguna fuente oficial entregó información verificable de Parral.")
    return interleave_facts_by_source(facts)


def is_secure_external_url(value):
    if not isinstance(value, str) or not value:
        return False
    try:
        parsed = urlsplit(value)
        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and not parsed.username
            and not parsed.password
            and parsed.port is None
        )
    except ValueError:
        return False


def is_secure_allowed_url(value, allowed_hosts):
    if not is_secure_external_url(value):
        return False
    try:
        return urlsplit(value).hostname in allowed_hosts
    except ValueError:
        return False


def normalize_news_text(value):
    if not isinstance(value, str):
        return ""
    parser = HtmlTextParser()
    parser.feed(value)
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()


def fetch_parral_news():
    municipal_html = fetch_official_page(
        NEWS_SOURCE_URL,
        {"parral.cl", "www.parral.cl"},
        max_bytes=NEWS_MAX_SOURCE_BYTES,
    )
    parser = ParralMunicipalNewsParser()
    parser.feed(municipal_html)
    if not parser.items:
        raise ValueError("La Municipalidad de Parral no publicó noticias disponibles.")
    return parser.items[:NEWS_MAX_ITEMS]


def encode_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return "pbkdf2_sha256${}${}${}".format(
        PASSWORD_ITERATIONS,
        salt.hex(),
        digest.hex(),
    )


def verify_password(password, encoded):
    try:
        algorithm, iteration_text, salt_hex, digest_hex = encoded.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iteration_text)
        if not 100_000 <= iterations <= 2_000_000:
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            iterations,
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (AttributeError, ValueError):
        return False


class GoogleOAuthError(ValueError):
    pass


def google_oauth_settings():
    client_id = os.environ.get("CIUDAD_GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("CIUDAD_GOOGLE_CLIENT_SECRET", "").strip()
    public_url = os.environ.get(
        "CIUDAD_PUBLIC_URL",
        "http://127.0.0.1:8000",
    ).strip().rstrip("/")
    try:
        parsed_url = urlsplit(public_url)
        hostname = parsed_url.hostname
        parsed_url.port
    except ValueError:
        return None
    if (
        not client_id
        or len(client_id) > 512
        or not client_secret
        or len(client_secret) > 512
        or parsed_url.scheme not in {"http", "https"}
        or not hostname
        or parsed_url.username
        or parsed_url.password
        or parsed_url.path not in {"", "/"}
        or parsed_url.query
        or parsed_url.fragment
        or (
            parsed_url.scheme != "https"
            and hostname not in {"localhost", "127.0.0.1", "::1"}
        )
    ):
        return None
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "public_url": public_url,
        "redirect_uri": "{}/api/google/oauth/callback".format(public_url),
        "is_secure": parsed_url.scheme == "https",
    }


def sanitize_google_registration_draft(value):
    if not isinstance(value, dict):
        raise ValueError("Los datos del registro no son válidos.")
    fields = {
        "full_name": (120, ""),
        "phone": (40, ""),
        "address": (255, ""),
        "plan_id": (64, ""),
        "featured_slots": (2, "0"),
        "superfeatured_banner_days": (4, "0"),
        "superfeatured_banner_title": (120, ""),
        "superfeatured_banner_brief": (1000, ""),
        "superfeatured_banner_content_mode": (8, "admin"),
        "superfeatured_banner_target_url": (2048, ""),
    }
    draft = {}
    for name, (max_length, default) in fields.items():
        field_value = value.get(name, default)
        if not isinstance(field_value, str) or len(field_value) > max_length:
            raise ValueError("Los datos del registro no son válidos.")
        draft[name] = field_value
    if (
        not draft["featured_slots"].isdigit()
        or not draft["superfeatured_banner_days"].isdigit()
        or draft["superfeatured_banner_content_mode"] not in {"admin", "customer"}
    ):
        raise ValueError("Los datos del registro no son válidos.")
    return draft


def exchange_google_code(code, settings):
    request = Request(
        "https://oauth2.googleapis.com/token",
        data=urlencode(
            {
                "code": code,
                "client_id": settings["client_id"],
                "client_secret": settings["client_secret"],
                "redirect_uri": settings["redirect_uri"],
                "grant_type": "authorization_code",
            }
        ).encode("ascii"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            token_payload = json.loads(response.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise GoogleOAuthError("No se pudo completar la autenticación con Google.") from error
    if not isinstance(token_payload, dict) or not isinstance(token_payload.get("id_token"), str):
        raise GoogleOAuthError("Google no entregó un token de identidad válido.")
    return token_payload["id_token"]


def verify_google_id_token(token, client_id):
    try:
        claims = id_token.verify_oauth2_token(
            token,
            GoogleAuthRequest(),
            client_id,
        )
    except (GoogleAuthError, ValueError) as error:
        raise GoogleOAuthError("No se pudo verificar la identidad de Google.") from error
    if not isinstance(claims, dict):
        raise GoogleOAuthError("Google no entregó una identidad válida.")
    return claims


def password_reset_email_settings():
    host = os.environ.get("CIUDAD_SMTP_HOST", "").strip()
    username = os.environ.get("CIUDAD_SMTP_USERNAME", "").strip()
    password = os.environ.get("CIUDAD_SMTP_PASSWORD", "")
    sender = os.environ.get("CIUDAD_SMTP_FROM", "").strip()
    public_url = os.environ.get("CIUDAD_PUBLIC_URL", "http://127.0.0.1:8000").strip()
    try:
        port = int(os.environ.get("CIUDAD_SMTP_PORT", "587"))
        parsed_url = urlsplit(public_url)
    except ValueError:
        return None
    if (
        not host
        or "\r" in host
        or "\n" in host
        or not username
        or not password
        or not EMAIL_PATTERN.fullmatch(sender)
        or not 1 <= port <= 65535
        or parsed_url.scheme not in ("http", "https")
        or not parsed_url.netloc
        or parsed_url.username
        or parsed_url.password
        or parsed_url.path not in ("", "/")
        or parsed_url.query
        or parsed_url.fragment
    ):
        return None
    return {
        "host": host,
        "port": port,
        "username": username,
        "password": password,
        "sender": sender,
        "public_url": public_url.rstrip("/"),
    }


def send_password_reset_email(recipient, reset_url, settings):
    message = EmailMessage()
    message["Subject"] = "Restablece tu contraseña de Ciudad"
    message["From"] = settings["sender"]
    message["To"] = recipient
    message.set_content(
        "Recibimos una solicitud para cambiar la contraseña de tu cuenta de Ciudad.\n\n"
        "Para crear una nueva contraseña, abre este enlace antes de 30 minutos:\n"
        "{}\n\n"
        "Si no solicitaste este cambio, puedes ignorar este mensaje.".format(reset_url)
    )
    smtp_class = smtplib.SMTP_SSL if settings["port"] == 465 else smtplib.SMTP
    with smtp_class(settings["host"], settings["port"], timeout=10) as smtp:
        if settings["port"] != 465:
            smtp.starttls()
        smtp.login(settings["username"], settings["password"])
        smtp.send_message(message)


def send_membership_reminder_email(recipient, plan_name, expires_on, days_remaining, settings):
    message = EmailMessage()
    message["Subject"] = "Tu plan comercial vence pronto"
    message["From"] = settings["sender"]
    message["To"] = recipient
    if days_remaining:
        expiry_text = "vence el {} (quedan {} días)".format(expires_on, days_remaining)
    else:
        expiry_text = "vence hoy, {}".format(expires_on)
    message.set_content(
        "Hola,\n\n"
        "Tu plan {} {}. Renueva tu membresía para mantener tus publicaciones visibles.\n\n"
        "Si tu pago ya fue registrado, puedes ignorar este aviso.\n".format(
            plan_name, expiry_text
        )
    )
    smtp_class = smtplib.SMTP_SSL if settings["port"] == 465 else smtplib.SMTP
    with smtp_class(settings["host"], settings["port"], timeout=10) as smtp:
        if settings["port"] != 465:
            smtp.starttls()
        smtp.login(settings["username"], settings["password"])
        smtp.send_message(message)


def send_business_review_notification_email(
    recipient,
    business_name,
    reviewer_name,
    rating,
    comment,
    settings,
):
    message = EmailMessage()
    message["Subject"] = "Nueva valoración o comentario en tu local"
    message["From"] = settings["sender"]
    message["To"] = recipient
    content = [
        "Tu local {} recibió una nueva valoración.".format(business_name),
        "Cliente: {}".format(reviewer_name or "Usuario registrado"),
        "Atención/calidad: {} de 5 estrellas.".format(rating),
    ]
    if comment:
        content.extend(("", "Comentario:", comment))
    message.set_content("\n".join(content))
    smtp_class = smtplib.SMTP_SSL if settings["port"] == 465 else smtplib.SMTP
    with smtp_class(settings["host"], settings["port"], timeout=10) as smtp:
        if settings["port"] != 465:
            smtp.starttls()
        smtp.login(settings["username"], settings["password"])
        smtp.send_message(message)


def create_local_admin(email, password, full_name="Administrador"):
    normalized_email = email.strip().lower()
    if len(normalized_email) > 254 or not EMAIL_PATTERN.fullmatch(normalized_email):
        raise ValueError("Ingresa un correo electrónico válido.")
    if not is_valid_new_password(password):
        raise ValueError("La contraseña debe tener entre 12 y 128 caracteres.")

    with connect_database() as connection:
        existing = connection.execute(
            "SELECT id FROM users WHERE email = ?",
            (normalized_email,),
        ).fetchone()
        if existing:
            user_id = existing["id"]
            connection.execute(
                """
                UPDATE users
                SET full_name = ?, password_hash = ?, is_demo = 0, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (full_name.strip() or "Administrador", encode_password(password), user_id),
            )
        else:
            user_id = str(uuid.uuid4())
            connection.execute(
                """
                INSERT INTO users (id, email, full_name, password_hash)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, normalized_email, full_name.strip() or "Administrador", encode_password(password)),
            )
        connection.execute(
            "INSERT OR IGNORE INTO user_roles (user_id, role) VALUES (?, 'admin')",
            (user_id,),
        )
        connection.execute(
            "INSERT OR IGNORE INTO user_roles (user_id, role) VALUES (?, 'publisher')",
            (user_id,),
        )
        connection.execute(
            "UPDATE businesses SET owner_id = ? WHERE owner_id IS NULL",
            (user_id,),
        )
        connection.execute(
            "UPDATE event_flash_posts SET owner_id = ? WHERE owner_id IS NULL",
            (user_id,),
        )
    return user_id


def map_business(row, viewer=None):
    photos = json.loads(row["gallery_urls_json"] or "[]")
    return {
        "id": row["id"],
        "name": row["name"],
        "categoryId": row["category_id"],
        "category": row["category_name"].upper(),
        "description": row["description"],
        "address": row["address"],
        "phone": row["phone"],
        "email": row["email"],
        "whatsappPhone": row["whatsapp_phone"] or row["phone"],
        "whatsappMessage": row["whatsapp_message"],
        "coordinates": [row["longitude"], row["latitude"]],
        "rating": row["rating"],
        "reviewCount": row["review_count"],
        "color": row["brand_color"],
        "logoImage": row["logo_url"],
        "logoThumbnail": image_thumbnail_url(row["logo_url"]),
        "promotion": row["promotion"],
        "coverImage": row["cover_image_url"],
        "coverThumbnail": image_thumbnail_url(row["cover_image_url"]),
        "storyCount": row["story_count"] if "story_count" in row.keys() else 0,
        "canAddStory": bool(
            viewer
            and (
                "admin" in viewer["roles"]
                or ("owner_id" in row.keys() and row["owner_id"] == viewer["id"])
            )
        ),
        "featuredByOwner": bool(row["featured_by_owner"]) if "featured_by_owner" in row.keys() else False,
        "featuredByAdmin": bool(row["featured_by_admin"]) if "featured_by_admin" in row.keys() else False,
        "promotions": [row["promotion"]] if row["promotion"] else [],
        "photos": photos,
        "photoThumbnails": [image_thumbnail_url(photo) for photo in photos],
        "socials": json.loads(row["social_links_json"] or "{}"),
    }


def parse_business_review_route(path):
    parts = path.split("/")
    if len(parts) == 5 and parts[:3] == ["", "api", "businesses"] and parts[4] == "reviews":
        business_id = unquote(parts[3])
        if business_id and "/" not in business_id:
            return business_id, None
    if (
        len(parts) == 6
        and parts[:3] == ["", "api", "businesses"]
        and parts[4] == "reviews"
    ):
        business_id = unquote(parts[3])
        review_id = unquote(parts[5])
        if business_id and review_id and "/" not in business_id and "/" not in review_id:
            return business_id, review_id
    return None


def business_review_totals(connection, business_id):
    return connection.execute(
        """
        SELECT COALESCE(AVG(rating), 0) AS rating, COUNT(*) AS review_count
        FROM business_reviews
        WHERE business_id = ? AND is_published = 1
        """,
        (business_id,),
    ).fetchone()


def update_business_review_totals(connection, business_id):
    connection.execute(
        """
        UPDATE businesses
        SET rating = (
              SELECT COALESCE(AVG(rating), 0)
              FROM business_reviews
              WHERE business_id = ? AND is_published = 1
            ),
            review_count = (
              SELECT COUNT(*)
              FROM business_reviews
              WHERE business_id = ? AND is_published = 1
            ),
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (business_id, business_id, business_id),
    )


def story_media_path(media_url):
    if not isinstance(media_url, str) or not STORY_MEDIA_PATTERN.fullmatch(media_url):
        raise ValueError("El archivo de historia no es válido.")
    media_path = (ROOT / media_url.lstrip("/")).resolve()
    try:
        media_path.relative_to((ROOT / "uploads" / "stories").resolve())
    except ValueError as error:
        raise ValueError("El archivo de historia no es válido.") from error
    return media_path


def remove_story_media(media_urls):
    removed_all = True
    for media_url in media_urls:
        if not media_url:
            continue
        try:
            thumbnail_url = image_thumbnail_url(media_url)
            if thumbnail_url:
                thumbnail_path = (ROOT / thumbnail_url.lstrip("/")).resolve()
                if thumbnail_path.is_file():
                    thumbnail_path.unlink()
            media_path = story_media_path(media_url)
            if media_path.is_file():
                media_path.unlink()
        except (OSError, ValueError) as error:
            sys.stderr.write("No se pudo eliminar un archivo de historia: %s\n" % error)
            removed_all = False
    return removed_all


def cleanup_expired_stories():
    now = datetime.now(timezone.utc)
    now_text = now.isoformat(timespec="seconds")
    upload_cutoff = (now - STORY_LIFETIME).isoformat(timespec="seconds")
    with _story_cleanup_lock, _story_lock:
        with connect_database() as connection:
            expired_stories = connection.execute(
                """
                SELECT id, image_url, audio_url FROM stories
                WHERE expires_at <= ?
                """,
                (now_text,),
            ).fetchall()
            abandoned_uploads = connection.execute(
                """
                SELECT id, media_url FROM story_uploads
                WHERE created_at <= ?
                """,
                (upload_cutoff,),
            ).fetchall()

        removed_story_ids = [
            story["id"]
            for story in expired_stories
            if remove_story_media((story["image_url"], story["audio_url"]))
        ]
        removed_upload_ids = [
            upload["id"]
            for upload in abandoned_uploads
            if remove_story_media((upload["media_url"],))
        ]
        with connect_database() as connection:
            connection.executemany(
                "DELETE FROM stories WHERE id = ? AND expires_at <= ?",
                ((story_id, now_text) for story_id in removed_story_ids),
            )
            connection.executemany(
                "DELETE FROM story_uploads WHERE id = ? AND created_at <= ?",
                ((upload_id, upload_cutoff) for upload_id in removed_upload_ids),
            )


def serialize_story(row):
    return {
        "id": row["id"],
        "business_id": row["business_id"],
        "story_type": row["story_type"],
        "text": row["text_content"],
        "image_url": row["image_url"],
        "image_thumbnail_url": image_thumbnail_url(row["image_url"]),
        "audio_url": row["audio_url"],
        "audio_name": row["audio_name"],
        "created_at": row["created_at"],
        "expires_at": row["expires_at"],
    }


def add_one_month(start_date):
    month_index = start_date.month
    year = start_date.year + (month_index // 12)
    month = month_index % 12 + 1
    day = min(start_date.day, calendar.monthrange(year, month)[1])
    return start_date.replace(year=year, month=month, day=day)


def validate_featured_slots(value, maximum):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(
            "Selecciona entre 0 y {} publicaciones destacadas según tu plan.".format(maximum)
        )
    return value


def get_pricing_amount(connection, price_type, duration_days, plan_id=""):
    price = connection.execute(
        """
        SELECT amount_clp FROM pricing_options
        WHERE price_type = ? AND plan_id = ? AND duration_days = ? AND is_active = 1
        """,
        (price_type, plan_id, duration_days),
    ).fetchone()
    if not price:
        raise ValueError("No hay un precio activo configurado para esta opción.")
    return price["amount_clp"]


def get_site_mode(connection):
    setting = connection.execute(
        "SELECT value_json FROM site_settings WHERE key = 'site_mode'"
    ).fetchone()
    if not setting:
        return "paid"
    try:
        value = json.loads(setting["value_json"])
    except json.JSONDecodeError as error:
        raise ValueError("La configuración del modo del sitio no es válida.") from error
    mode = value.get("mode") if isinstance(value, dict) else None
    if mode not in {"free", "paid"}:
        raise ValueError("La configuración del modo del sitio no es válida.")
    return mode


def get_client_membership(connection, owner_id, today=None):
    today = today or datetime.now().date()
    assignment = connection.execute(
        """
        SELECT plans.id, plans.name, plans.amount_clp, plans.billing_period,
               plans.max_businesses, assignments.payment_method,
               assignments.featured_slots,
               assignments.quoted_plan_amount_clp,
               assignments.quoted_featured_unit_price_clp,
               assignments.created_at AS plan_assigned_at
        FROM client_plan_assignments assignments
        JOIN plans ON plans.id = assignments.plan_id
        WHERE assignments.client_id = ?
        """,
        (owner_id,),
    ).fetchone()
    if not assignment:
        return None

    membership = dict(assignment)
    membership["amount_clp"] = assignment["quoted_plan_amount_clp"]
    payments = connection.execute(
        """
        SELECT id, paid_at FROM payments
        WHERE owner_id = ? AND plan_id = ? AND status = 'approved'
          AND paid_at IS NOT NULL
          AND created_at >= ?
        ORDER BY paid_at, created_at
        """,
        (owner_id, assignment["id"], assignment["plan_assigned_at"]),
    ).fetchall()
    membership.update({
        "is_paid": False,
        "paid_at": "",
        "expires_on": "",
        "days_remaining": None,
        "payment_id": None,
    })
    if not payments:
        return membership

    expires_on = None
    latest_payment = None
    for payment in payments:
        try:
            paid_date = datetime.fromisoformat(payment["paid_at"]).date()
        except ValueError as error:
            raise ValueError("La fecha de pago guardada no es válida.") from error
        period_start = max(paid_date, expires_on) if expires_on else paid_date
        expires_on = add_one_month(period_start)
        latest_payment = payment

    membership.update({
        "is_paid": today <= expires_on,
        "paid_at": datetime.fromisoformat(latest_payment["paid_at"]).date().isoformat(),
        "expires_on": expires_on.isoformat(),
        "days_remaining": (expires_on - today).days,
        "payment_id": latest_payment["id"],
    })
    return membership


def can_request_plan_renewal(membership, today=None):
    if not membership or not membership["expires_on"]:
        return False
    today = today or datetime.now().date()
    expires_on = datetime.fromisoformat(membership["expires_on"]).date()
    return expires_on <= today + timedelta(days=1)


def remove_business_from_featured_promotions(connection, business_id):
    active_requests = connection.execute(
        """
        SELECT requests.id
        FROM featured_publication_requests requests
        JOIN featured_publication_request_items items
          ON items.request_id = requests.id
        WHERE items.business_id = ? AND requests.status = 'active'
        """,
        (business_id,),
    ).fetchall()
    pending_requests = connection.execute(
        """
        SELECT requests.id
        FROM featured_publication_requests requests
        JOIN featured_publication_request_items items
          ON items.request_id = requests.id
        WHERE items.business_id = ? AND requests.status = 'pending'
        """,
        (business_id,),
    ).fetchall()
    for request in pending_requests:
        connection.execute(
            """
            DELETE FROM featured_publication_request_items
            WHERE request_id = ? AND business_id = ?
            """,
            (request["id"], business_id),
        )
        remaining_count = connection.execute(
            """
            SELECT COUNT(*) FROM featured_publication_request_items
            WHERE request_id = ?
            """,
            (request["id"],),
        ).fetchone()[0]
        if remaining_count:
            connection.execute(
                """
                UPDATE featured_publication_requests
                SET amount_clp = unit_price_clp * ?
                WHERE id = ?
                """,
                (remaining_count, request["id"]),
            )
        else:
            connection.execute(
                """
                UPDATE featured_publication_requests
                SET status = 'cancelled'
                WHERE id = ?
                """,
                (request["id"],),
            )
    connection.execute(
        "DELETE FROM featured_publication_request_items WHERE business_id = ?",
        (business_id,),
    )
    for request in active_requests:
        remaining_count = connection.execute(
            """
            SELECT COUNT(*) FROM featured_publication_request_items
            WHERE request_id = ?
            """,
            (request["id"],),
        ).fetchone()[0]
        if not remaining_count:
            connection.execute(
                """
                UPDATE featured_publication_requests
                SET status = 'cancelled'
                WHERE id = ?
                """,
                (request["id"],),
            )


def has_paid_plan(connection, owner_id):
    membership = get_client_membership(connection, owner_id)
    return bool(membership and membership["is_paid"])


def synchronize_membership_publications(connection, owner_id=None, today=None):
    if get_site_mode(connection) == "free":
        return
    today = today or datetime.now().date()
    if owner_id:
        if connection.execute(
            """
            SELECT 1 FROM user_roles
            WHERE user_id = ? AND role = 'admin'
            """,
            (owner_id,),
        ).fetchone():
            return
        owner_ids = [owner_id]
    else:
        owner_ids = [
            row["id"] for row in connection.execute(
                """
                SELECT users.id FROM users
                JOIN user_roles ON user_roles.user_id = users.id
                WHERE user_roles.role = 'publisher' AND users.is_active = 1
                  AND NOT EXISTS (
                    SELECT 1 FROM user_roles admin_roles
                    WHERE admin_roles.user_id = users.id AND admin_roles.role = 'admin'
                  )
                """
            ).fetchall()
        ]
    for current_owner_id in owner_ids:
        membership = get_client_membership(connection, current_owner_id, today)
        if membership and membership["is_paid"]:
            connection.execute(
                """
                UPDATE businesses
                SET status = 'active', suspension_reason = '', updated_at = CURRENT_TIMESTAMP
                WHERE owner_id = ? AND status = 'suspended'
                  AND suspension_reason = 'plan_expired'
                """,
                (current_owner_id,),
            )
        else:
            connection.execute(
                """
                UPDATE businesses
                SET status = 'suspended', suspension_reason = 'plan_expired',
                    updated_at = CURRENT_TIMESTAMP
                WHERE owner_id = ? AND status = 'active'
                """,
                (current_owner_id,),
            )


def send_due_membership_reminders(today=None):
    global _membership_smtp_warning_logged
    today = today or datetime.now().date()
    with connect_database() as connection:
        if get_site_mode(connection) == "free":
            return 0
    settings = password_reset_email_settings()
    if not settings:
        if not _membership_smtp_warning_logged:
            sys.stderr.write(
                "Avisos de vencimiento deshabilitados: configura las variables CIUDAD_SMTP_*.\n"
            )
            _membership_smtp_warning_logged = True
        return 0

    with _membership_maintenance_lock:
        with connect_database() as connection:
            rows = connection.execute(
                """
                SELECT payments.id, payments.paid_at, users.email, plans.name
                FROM payments
                JOIN users ON users.id = payments.owner_id AND users.is_active = 1
                JOIN plans ON plans.id = payments.plan_id
                JOIN client_plan_assignments assignments
                  ON assignments.client_id = payments.owner_id
                 AND assignments.plan_id = payments.plan_id
                WHERE payments.status = 'approved' AND payments.paid_at IS NOT NULL
                  AND payments.created_at >= assignments.created_at
                  AND payments.id = (
                    SELECT latest.id FROM payments latest
                    WHERE latest.owner_id = payments.owner_id
                      AND latest.plan_id = payments.plan_id
                      AND latest.status = 'approved' AND latest.paid_at IS NOT NULL
                    ORDER BY latest.paid_at DESC, latest.created_at DESC
                    LIMIT 1
                  )
                """
            ).fetchall()
        sent = 0
        for payment in rows:
            paid_date = datetime.fromisoformat(payment["paid_at"]).date()
            expires_on = add_one_month(paid_date)
            days_remaining = (expires_on - today).days
            if not 0 <= days_remaining <= MEMBERSHIP_REMINDER_DAYS:
                continue
            reminder_date = today.isoformat()
            with connect_database() as connection:
                exists = connection.execute(
                    """
                    SELECT 1 FROM membership_reminders
                    WHERE payment_id = ? AND reminder_date = ?
                    """,
                    (payment["id"], reminder_date),
                ).fetchone()
            if exists:
                continue
            try:
                send_membership_reminder_email(
                    payment["email"],
                    payment["name"],
                    expires_on.isoformat(),
                    days_remaining,
                    settings,
                )
            except (OSError, smtplib.SMTPException) as error:
                sys.stderr.write(
                    "No se pudo enviar aviso de vencimiento (%s).\n"
                    % error.__class__.__name__
                )
                continue
            with connect_database() as connection:
                connection.execute(
                    """
                    INSERT OR IGNORE INTO membership_reminders (payment_id, reminder_date)
                    VALUES (?, ?)
                    """,
                    (payment["id"], reminder_date),
                )
            sent += 1
        return sent


def maintain_memberships(today=None):
    with connect_database() as connection:
        if get_site_mode(connection) == "free":
            return 0
        synchronize_membership_publications(connection, today=today)
    return send_due_membership_reminders(today=today)


def membership_maintenance_loop(stop_event):
    while not stop_event.is_set():
        try:
            maintain_memberships()
        except (sqlite3.Error, OSError, ValueError, TypeError) as error:
            sys.stderr.write("No se pudo actualizar membresías: %s\n" % error)
        stop_event.wait(MEMBERSHIP_MAINTENANCE_INTERVAL)


def story_cleanup_loop(stop_event):
    while not stop_event.is_set():
        try:
            cleanup_expired_stories()
        except (sqlite3.Error, OSError, ValueError, TypeError) as error:
            sys.stderr.write("No se pudieron eliminar historias vencidas: %s\n" % error)
        stop_event.wait(STORY_CLEANUP_INTERVAL)


def validate_publication_fields(payload, allow_incomplete=False):
    name = payload.get("name", "")
    description = payload.get("description", "")
    address = payload.get("address", "")
    phone = payload.get("phone", "")
    email = payload.get("email", "")
    whatsapp_phone = payload.get("whatsapp_phone", "")
    logo_url = payload.get("logo_url", "")
    cover_image_url = payload.get("cover_image_url", "")
    photos = payload.get("photos", [])
    social_links = payload.get("social_links", {})
    latitude = payload.get("latitude")
    longitude = payload.get("longitude")

    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
        raise ValueError("El nombre del local es obligatorio y no puede superar 120 caracteres.")
    if not isinstance(description, str) or len(description.strip()) > 2000:
        raise ValueError("La descripción no puede superar 2000 caracteres.")
    if not isinstance(address, str) or len(address.strip()) > 255:
        raise ValueError("La dirección no puede superar 255 caracteres.")
    if not isinstance(phone, str) or len(phone.strip()) > 40:
        raise ValueError("El teléfono no puede superar 40 caracteres.")
    if not isinstance(email, str) or len(email.strip()) > 254:
        raise ValueError("El correo del local no es válido.")
    email = email.strip().lower()
    if email and not EMAIL_PATTERN.fullmatch(email):
        raise ValueError("Ingresa un correo válido para el local.")
    if not isinstance(whatsapp_phone, str) or len(whatsapp_phone.strip()) > 40:
        raise ValueError("El número de WhatsApp no puede superar 40 caracteres.")
    if not isinstance(logo_url, str) or len(logo_url) > 2048:
        raise ValueError("La foto de perfil no es válida.")
    if not isinstance(cover_image_url, str) or len(cover_image_url) > 2048:
        raise ValueError("La imagen de portada no es válida.")
    if not cover_image_url and not allow_incomplete:
        raise ValueError("Selecciona una imagen de portada para la publicación.")

    whatsapp_phone = whatsapp_phone.strip() or phone.strip()
    whatsapp_digits = re.sub(r"\D", "", whatsapp_phone)
    if whatsapp_phone and not 7 <= len(whatsapp_digits) <= 15:
        raise ValueError("Ingresa un número de WhatsApp válido, con código de país.")
    if not isinstance(photos, list) or len(photos) > 10:
        raise ValueError("La galería admite un máximo de 10 imágenes.")
    if any(not isinstance(photo, str) for photo in photos):
        raise ValueError("Una de las imágenes de la galería no es válida.")
    if not isinstance(social_links, dict):
        raise ValueError("Los enlaces de redes sociales no son válidos.")

    validated_social_links = {}
    for network in ("instagram", "facebook", "website"):
        link = social_links.get(network, "")
        if not isinstance(link, str) or len(link.strip()) > 2048:
            raise ValueError("El enlace de {} no es válido.".format(network))
        link = link.strip()
        if not link:
            continue
        parsed_link = urlsplit(link)
        if (
            parsed_link.scheme not in ("http", "https")
            or not parsed_link.netloc
            or not parsed_link.hostname
            or parsed_link.username
            or parsed_link.password
        ):
            raise ValueError("El enlace de {} debe comenzar con http:// o https://.".format(network))
        validated_social_links[network] = link

    if latitude is None and longitude is None and allow_incomplete:
        pass
    elif (
        isinstance(latitude, bool)
        or not isinstance(latitude, (int, float))
        or not math.isfinite(latitude)
        or not -90 <= latitude <= 90
        or isinstance(longitude, bool)
        or not isinstance(longitude, (int, float))
        or not math.isfinite(longitude)
        or not -180 <= longitude <= 180
    ):
        raise ValueError("Ingresa coordenadas válidas para ubicar el local.")

    for photo in photos:
        validate_business_image_url(photo, "Una de las imágenes de la galería")
    if logo_url:
        validate_business_image_url(logo_url, "La foto de perfil")
    if cover_image_url:
        validate_business_image_url(cover_image_url, "La imagen de portada")

    return {
        "name": name.strip(),
        "description": description.strip(),
        "address": address.strip(),
        "phone": phone.strip(),
        "email": email,
        "whatsapp_phone": whatsapp_digits,
        "logo_url": logo_url,
        "cover_image_url": cover_image_url,
        "photos": photos,
        "social_links": validated_social_links,
        "latitude": latitude,
        "longitude": longitude,
    }


def validate_business_image_url(image_url, label):
    if not re.fullmatch(r"/uploads/businesses/[a-f0-9]{32}\.(?:jpg|png|webp|gif)", image_url):
        raise ValueError("{} no es válida.".format(label))
    image_path = (ROOT / image_url.lstrip("/")).resolve()
    try:
        image_path.relative_to((ROOT / "uploads" / "businesses").resolve())
    except ValueError as error:
        raise ValueError("{} no es válida.".format(label)) from error
    if not image_path.is_file():
        raise ValueError("{} ya no está disponible.".format(label))


def image_dimensions(image_data, extension):
    if extension == ".png" and len(image_data) >= 24:
        width = int.from_bytes(image_data[16:20], "big")
        height = int.from_bytes(image_data[20:24], "big")
    elif extension == ".gif" and len(image_data) >= 10:
        width = int.from_bytes(image_data[6:8], "little")
        height = int.from_bytes(image_data[8:10], "little")
    elif extension == ".jpg":
        width = height = 0
        offset = 2
        frame_markers = {
            0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
            0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
        }
        while offset + 4 <= len(image_data):
            while offset < len(image_data) and image_data[offset] != 0xFF:
                offset += 1
            while offset < len(image_data) and image_data[offset] == 0xFF:
                offset += 1
            if offset >= len(image_data):
                break
            marker = image_data[offset]
            offset += 1
            if marker in {0xD8, 0xD9, 0x01} or 0xD0 <= marker <= 0xD7:
                continue
            if offset + 2 > len(image_data):
                break
            segment_length = int.from_bytes(image_data[offset:offset + 2], "big")
            if segment_length < 2:
                break
            if marker in frame_markers and segment_length >= 7:
                height = int.from_bytes(image_data[offset + 3:offset + 5], "big")
                width = int.from_bytes(image_data[offset + 5:offset + 7], "big")
                break
            offset += segment_length
    elif extension == ".webp" and len(image_data) >= 12:
        width = height = 0
        offset = 12
        while offset + 8 <= len(image_data):
            chunk_type = image_data[offset:offset + 4]
            chunk_size = int.from_bytes(image_data[offset + 4:offset + 8], "little")
            chunk_start = offset + 8
            if chunk_type == b"VP8X" and len(image_data) >= chunk_start + 10:
                width = 1 + int.from_bytes(image_data[chunk_start + 4:chunk_start + 7], "little")
                height = 1 + int.from_bytes(image_data[chunk_start + 7:chunk_start + 10], "little")
                break
            if chunk_type == b"VP8L" and len(image_data) >= chunk_start + 5:
                if image_data[chunk_start] != 0x2F:
                    break
                bits = image_data[chunk_start + 1:chunk_start + 5]
                width = 1 + ((bits[1] & 0x3F) << 8) + bits[0]
                height = 1 + ((bits[3] & 0x0F) << 10) + (bits[2] << 2) + ((bits[1] & 0xC0) >> 6)
                break
            if chunk_type == b"VP8 " and len(image_data) >= chunk_start + 10:
                frame_header = image_data[chunk_start:chunk_start + 10]
                if frame_header[3:6] != b"\x9d\x01\x2a":
                    break
                width = int.from_bytes(frame_header[6:8], "little") & 0x3FFF
                height = int.from_bytes(frame_header[8:10], "little") & 0x3FFF
                break
            offset = chunk_start + chunk_size + (chunk_size & 1)
    else:
        width = height = 0

    if not width or not height:
        raise ValueError("No se pudieron leer las dimensiones de la imagen de portada.")
    return width, height


def insert_publication(connection, owner_id, category_id, fields, status):
    category = connection.execute(
        "SELECT id FROM categories WHERE id = ? AND is_active = 1",
        (category_id,),
    ).fetchone()
    if not category:
        raise ValueError("La categoría seleccionada no está disponible.")

    slug_base = unicodedata.normalize("NFKD", fields["name"])
    slug_base = "".join(character for character in slug_base if not unicodedata.combining(character))
    slug_base = re.sub(r"[^a-z0-9]+", "-", slug_base.lower()).strip("-") or "local"
    slug = slug_base
    suffix = 2
    while connection.execute("SELECT 1 FROM businesses WHERE slug = ?", (slug,)).fetchone():
        slug = "{}-{}".format(slug_base, suffix)
        suffix += 1

    publication_id = str(uuid.uuid4())
    photos = fields["photos"]
    connection.execute(
        """
        INSERT INTO businesses (
          id, owner_id, category_id, name, slug, description, address,
          phone, email, whatsapp_phone, latitude, longitude, logo_url, cover_image_url,
          gallery_urls_json, social_links_json, status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            publication_id,
            owner_id,
            category_id,
            fields["name"],
            slug,
            fields["description"],
            fields["address"],
            fields["phone"],
            fields["email"],
            fields["whatsapp_phone"],
            fields["latitude"],
            fields["longitude"],
            fields["logo_url"],
            fields["cover_image_url"],
            json.dumps(photos),
            json.dumps(fields["social_links"]),
            status,
        ),
    )
    return publication_id


class PortalHandler(BaseHTTPRequestHandler):
    server_version = "CiudadLocal/1.0"

    def log_message(self, format_string, *args):
        message = format_string % args
        message = re.sub(
            r"(?i)([?&]reset_token=)[^&\s]+",
            r"\1[redacted]",
            message,
        )
        sys.stderr.write("%s - %s\n" % (self.address_string(), message))

    def send_json(self, status, payload, headers=None):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if headers:
            for name, value in headers.items():
                for header_value in value if isinstance(value, (list, tuple)) else (value,):
                    self.send_header(name, header_value)
        self.end_headers()
        self.wfile.write(body)

    def send_redirect(self, location, cookies=()):
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        for cookie in cookies:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()

    def read_json(self):
        if self.headers.get_content_type() != "application/json":
            raise ValueError("El contenido debe enviarse como application/json.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValueError("El tamaño de la solicitud no es válido.") from error
        if length < 1 or length > 32_768:
            raise ValueError("La solicitud debe contener JSON de hasta 32 KB.")
        try:
            payload = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ValueError("El cuerpo JSON no es válido.") from error
        if not isinstance(payload, dict):
            raise ValueError("El cuerpo JSON debe ser un objeto.")
        return payload

    def request_path(self):
        return urlsplit(self.path).path

    def cookie_value(self, name):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except CookieError:
            return None
        morsel = cookie.get(name)
        return morsel.value if morsel else None

    def cookie_token(self):
        return self.cookie_value(SESSION_COOKIE)

    def make_cookie_header(self, name, value, max_age, same_site="Lax", secure=False):
        cookie = "{}={}; Path=/; HttpOnly; SameSite={}; Max-Age={}".format(
            name,
            value,
            same_site,
            int(max_age),
        )
        if secure:
            cookie += "; Secure"
        return cookie

    def current_user(self):
        token = self.cookie_token()
        if not token:
            return None
        token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with connect_database() as connection:
            row = connection.execute(
                """
                SELECT users.id, users.email, users.full_name
                FROM sessions
                JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = ? AND sessions.expires_at > ?
                  AND users.is_active = 1
                """,
                (token_hash, now),
            ).fetchone()
            if not row:
                connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
                return None
            roles = connection.execute(
                "SELECT role FROM user_roles WHERE user_id = ? ORDER BY role",
                (row["id"],),
            ).fetchall()
        return {
            "id": row["id"],
            "email": row["email"],
            "full_name": row["full_name"],
            "roles": [role["role"] for role in roles],
        }

    def require_admin(self):
        user = self.current_user()
        if not user:
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "Inicia sesión para continuar."})
            return None
        if "admin" not in user["roles"]:
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Esta acción requiere rol de administrador."})
            return None
        return user

    def require_publisher(self):
        user = self.current_user()
        if not user:
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "Inicia sesión para continuar."})
            return None
        if "publisher" not in user["roles"]:
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Esta acción requiere una cuenta de cliente comercial."})
            return None
        return user

    def require_paid_site_mode(self):
        with connect_database() as connection:
            if get_site_mode(connection) == "paid":
                return True
        self.send_json(
            HTTPStatus.CONFLICT,
            {"error": "Los cobros y planes de pago no están disponibles en el modo gratuito."},
        )
        return False

    def require_story_author(self):
        user = self.current_user()
        if not user:
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "Inicia sesión para publicar historias."})
            return None
        if not {"admin", "publisher"}.intersection(user["roles"]):
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Solo Administración o el dueño de un local pueden publicar historias."})
            return None
        return user

    def validate_same_origin(self):
        origin = self.headers.get("Origin")
        if not origin:
            return True
        parsed = urlsplit(origin)
        return parsed.netloc == self.headers.get("Host") and parsed.scheme in ("http", "https")

    def do_GET(self):
        path = self.request_path()
        try:
            review_route = parse_business_review_route(path)
            if review_route and review_route[1] is None:
                self.handle_business_reviews(review_route[0])
            elif path == "/api/portal":
                self.handle_portal()
            elif path == "/api/news":
                self.handle_news()
            elif path.startswith("/api/stories/"):
                self.handle_public_stories(path)
            elif path.startswith("/api/admin/stories/"):
                if self.require_admin():
                    self.handle_admin_stories(path)
            elif path == "/api/indicators":
                self.handle_indicators()
            elif path == "/api/mascot/fact":
                self.handle_mascot_fact()
            elif path == "/api/session":
                self.handle_session()
            elif path == "/api/google/oauth/callback":
                self.handle_google_oauth_callback()
            elif path == "/api/google/registration":
                self.handle_google_registration_profile()
            elif path == "/api/account":
                self.handle_account()
            elif path == "/api/admin/summary":
                self.handle_admin_summary()
            elif path == "/api/admin/publications":
                self.handle_admin_publications()
            elif path == "/api/admin/motion-media":
                if self.require_admin():
                    self.handle_admin_motion_media()
            elif path == "/api/admin/site-popups":
                if self.require_admin():
                    self.handle_admin_site_popups()
            elif path == "/api/admin/clients":
                self.handle_admin_clients()
            elif path == "/api/admin/payments":
                self.handle_admin_payments()
            elif path == "/api/admin/pricing":
                if self.require_admin():
                    self.handle_admin_pricing()
            elif path == "/api/admin/featured-events":
                if self.require_admin():
                    self.handle_admin_featured_events()
            elif path == "/api/admin/superfeatured-banners":
                if self.require_admin():
                    self.handle_admin_superfeatured_banners()
            elif path == "/api/admin/featured-publications":
                if self.require_admin():
                    self.handle_admin_featured_publications()
            elif path == "/api/admin/event-flash":
                if self.require_admin():
                    self.handle_admin_event_flash()
            else:
                self.handle_static(path)
        except (sqlite3.Error, OSError, ValueError, TypeError) as error:
            self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(error)})

    def do_POST(self):
        if not self.validate_same_origin():
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Origen de solicitud no permitido."})
            return
        path = self.request_path()
        try:
            review_route = parse_business_review_route(path)
            if review_route and review_route[1] is None:
                self.handle_submit_business_review(review_route[0])
            elif path == "/api/google/oauth/start":
                self.handle_google_oauth_start()
            elif path == "/api/register/google":
                self.handle_google_registration()
            elif path == "/api/register":
                self.handle_register()
            elif path == "/api/account/plan-renewal":
                user = self.require_publisher()
                if user and self.require_paid_site_mode():
                    self.handle_request_plan_renewal(user)
            elif path == "/api/account/featured-events":
                user = self.require_publisher()
                if user and self.require_paid_site_mode():
                    self.handle_request_featured_event(user)
            elif path == "/api/account/superfeatured-banners":
                user = self.require_publisher()
                if user and self.require_paid_site_mode():
                    self.handle_request_superfeatured_banner(user)
            elif path.startswith("/api/account/superfeatured-banners/") and path.endswith("/upload"):
                user = self.require_publisher()
                if user:
                    self.handle_upload_superfeatured_banner(path, user)
            elif path == "/api/account/featured-publications":
                user = self.require_publisher()
                if user and self.require_paid_site_mode():
                    self.handle_create_featured_publication_request(user)
            elif path.startswith("/api/admin/featured-events/") and path.endswith("/confirm"):
                if self.require_admin() and self.require_paid_site_mode():
                    self.handle_confirm_featured_event(path)
            elif path == "/api/admin/superfeatured-banners":
                user = self.require_admin()
                if user:
                    self.handle_create_admin_superfeatured_banner(user)
            elif path.startswith("/api/admin/superfeatured-banners/") and path.endswith("/confirm"):
                if self.require_admin() and self.require_paid_site_mode():
                    self.handle_confirm_superfeatured_banner(path)
            elif path.startswith("/api/admin/superfeatured-banners/") and path.endswith("/upload"):
                if self.require_admin():
                    self.handle_upload_superfeatured_banner(path)
            elif path.startswith("/api/admin/superfeatured-banners/") and path.endswith("/approve"):
                if self.require_admin():
                    self.handle_approve_superfeatured_banner(path)
            elif path.startswith("/api/admin/featured-publications/") and path.endswith("/confirm"):
                if self.require_admin() and self.require_paid_site_mode():
                    self.handle_confirm_featured_publications(path)
            elif path == "/api/admin/event-flash":
                user = self.require_admin()
                if user:
                    self.handle_create_event_flash(user)
            elif path == "/api/admin/motion-media":
                if self.require_admin():
                    self.handle_create_youtube_motion_media()
            elif path == "/api/admin/motion-media/upload":
                if self.require_admin():
                    self.handle_upload_motion_media()
            elif path == "/api/admin/site-popups":
                if self.require_admin():
                    self.handle_create_site_popup()
            elif path == "/api/session":
                self.handle_login()
            elif path == "/api/session/logout":
                self.handle_logout()
            elif path == "/api/password-reset":
                self.handle_password_reset_request()
            elif path == "/api/password-reset/confirm":
                self.handle_password_reset_confirmation()
            elif path == "/api/admin/categories":
                user = self.require_admin()
                if user:
                    self.handle_create_category()
            elif path == "/api/admin/category-images":
                user = self.require_admin()
                if user:
                    self.handle_upload_category_image()
            elif path == "/api/admin/business-images":
                user = self.require_admin()
                if user:
                    self.handle_upload_business_image()
            elif path == "/api/admin/business-cover-images":
                user = self.require_admin()
                if user:
                    self.handle_upload_business_cover_image()
            elif path == "/api/account/business-images":
                user = self.require_publisher()
                if user:
                    self.handle_upload_account_business_image(user)
            elif path == "/api/account/business-cover-images":
                user = self.require_publisher()
                if user:
                    self.handle_upload_business_cover_image()
            elif path == "/api/stories/images":
                user = self.require_story_author()
                if user:
                    self.handle_upload_story_image(user)
            elif path == "/api/stories":
                user = self.require_story_author()
                if user:
                    self.handle_create_story(user)
            elif path == "/api/admin/stories/images":
                user = self.require_admin()
                if user:
                    self.handle_upload_story_image(user)
            elif path == "/api/admin/stories":
                user = self.require_admin()
                if user:
                    self.handle_create_story(user)
            elif path == "/api/admin/clients":
                user = self.require_admin()
                if user:
                    self.handle_create_client()
            elif path.startswith("/api/admin/clients/") and path.endswith("/payments"):
                user = self.require_admin()
                if user and self.require_paid_site_mode():
                    self.handle_record_client_payment(path)
            elif path == "/api/admin/publications":
                user = self.require_admin()
                if user:
                    self.handle_create_publication()
            elif path == "/api/account/publications":
                user = self.require_publisher()
                if user:
                    self.handle_create_account_publication(user)
            else:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Ruta no encontrada."})
        except (sqlite3.Error, OSError, ValueError, TypeError) as error:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})

    def do_PUT(self):
        if not self.validate_same_origin():
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Origen de solicitud no permitido."})
            return
        path = self.request_path()
        allowed_paths = (
            path == "/api/admin/map"
            or path == "/api/account"
            or path == "/api/account/featured-publications"
            or path == "/api/admin/pricing"
            or path.startswith("/api/admin/clients/")
            or path.startswith("/api/admin/publications/")
            or path.startswith("/api/account/publications/")
        )
        if not allowed_paths:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Ruta no encontrada."})
            return
        try:
            if path == "/api/admin/map":
                user = self.require_admin()
                if user:
                    self.handle_save_map(user)
            elif path == "/api/admin/pricing":
                if self.require_admin():
                    self.handle_update_admin_pricing()
            elif path.startswith("/api/admin/clients/"):
                if self.require_admin():
                    self.handle_update_client(path)
            elif path.startswith("/api/admin/publications/"):
                if self.require_admin():
                    self.handle_update_publication(path)
            elif path == "/api/account":
                user = self.require_publisher()
                if user:
                    self.handle_update_account(user)
            elif path == "/api/account/featured-publications":
                user = self.require_publisher()
                if user and self.require_paid_site_mode():
                    self.handle_update_featured_publications(user)
            else:
                user = self.require_publisher()
                if user:
                    self.handle_update_account_publication(user, path)
        except (sqlite3.Error, OSError, ValueError, TypeError) as error:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})

    def do_DELETE(self):
        if not self.validate_same_origin():
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Origen de solicitud no permitido."})
            return
        path = self.request_path()
        review_route = parse_business_review_route(path)
        if review_route and review_route[1] is not None:
            try:
                user = self.current_user()
                if not user:
                    self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "Inicia sesión para continuar."})
                    return
                self.handle_delete_business_review(
                    review_route[0],
                    review_route[1],
                    user,
                )
            except (sqlite3.Error, OSError, ValueError, TypeError) as error:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        if path.startswith("/api/stories/"):
            try:
                user = self.require_story_author()
                if user:
                    self.handle_delete_story(path, user)
            except (sqlite3.Error, OSError, ValueError, TypeError) as error:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        if path.startswith("/api/admin/stories/"):
            try:
                user = self.require_admin()
                if user:
                    self.handle_delete_story(path, user)
            except (sqlite3.Error, OSError, ValueError, TypeError) as error:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        if path.startswith("/api/account/stories/"):
            try:
                user = self.require_publisher()
                if user:
                    self.handle_delete_story(path, user)
            except (sqlite3.Error, OSError, ValueError, TypeError) as error:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        if path.startswith("/api/account/publications/"):
            try:
                user = self.require_publisher()
                if user:
                    self.handle_delete_account_publication(path, user)
            except (sqlite3.Error, OSError, ValueError, TypeError) as error:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        if path.startswith("/api/admin/event-flash/"):
            try:
                if self.require_admin():
                    self.handle_delete_event_flash(path)
            except (sqlite3.Error, OSError, ValueError, TypeError) as error:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        if path.startswith("/api/admin/motion-media/"):
            try:
                if self.require_admin():
                    self.handle_delete_motion_media(path)
            except (sqlite3.Error, OSError, ValueError, TypeError) as error:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        if path.startswith("/api/admin/site-popups/"):
            try:
                if self.require_admin():
                    self.handle_delete_site_popup(path)
            except (sqlite3.Error, OSError, ValueError, TypeError) as error:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
            return
        if not path.startswith("/api/admin/clients/") and not path.startswith("/api/admin/publications/"):
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Ruta no encontrada."})
            return
        try:
            if not self.require_admin():
                return
            if path.startswith("/api/admin/clients/"):
                self.handle_delete_client(path)
            else:
                self.handle_delete_publication(path)
        except (sqlite3.Error, OSError, ValueError, TypeError) as error:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
    def handle_business_reviews(self, business_id):
        viewer = self.current_user()
        with connect_database() as connection:
            business = connection.execute(
                """
                SELECT id, owner_id
                FROM businesses
                WHERE id = ? AND status = 'active'
                """,
                (business_id,),
            ).fetchone()
            if not business:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró el local comercial."})
                return
            review_rows = connection.execute(
                """
                SELECT business_reviews.id, business_reviews.rating,
                       business_reviews.comment, business_reviews.created_at,
                       users.full_name
                FROM business_reviews
                JOIN users ON users.id = business_reviews.customer_id
                WHERE business_reviews.business_id = ?
                  AND business_reviews.is_published = 1
                ORDER BY business_reviews.created_at DESC, business_reviews.id DESC
                """,
                (business_id,),
            ).fetchall()
            own_review = None
            if viewer:
                own_review = connection.execute(
                    """
                    SELECT rating, comment
                    FROM business_reviews
                    WHERE business_id = ? AND customer_id = ?
                    """,
                    (business_id, viewer["id"]),
                ).fetchone()
            totals = business_review_totals(connection, business_id)
        can_delete = bool(
            viewer
            and (
                "admin" in viewer["roles"]
                or business["owner_id"] == viewer["id"]
            )
        )
        self.send_json(
            HTTPStatus.OK,
            {
                "reviews": [
                    {
                        "id": row["id"],
                        "reviewerName": row["full_name"] or "Usuario registrado",
                        "rating": row["rating"],
                        "comment": row["comment"],
                        "createdAt": row["created_at"],
                        "canDelete": can_delete,
                    }
                    for row in review_rows
                ],
                "myReview": (
                    {"rating": own_review["rating"], "comment": own_review["comment"]}
                    if own_review
                    else None
                ),
                "canReview": bool(viewer),
                "rating": totals["rating"],
                "reviewCount": totals["review_count"],
            },
        )

    def handle_submit_business_review(self, business_id):
        viewer = self.current_user()
        if not viewer:
            self.send_json(
                HTTPStatus.UNAUTHORIZED,
                {"error": "Inicia sesión o regístrate para comentar y valorar este local."},
            )
            return
        payload = self.read_json()
        rating = payload.get("rating")
        comment = payload.get("comment", "")
        if isinstance(rating, bool) or not isinstance(rating, int) or not 1 <= rating <= 5:
            raise ValueError("Selecciona una valoración entre 1 y 5 estrellas.")
        if not isinstance(comment, str):
            raise ValueError("El comentario no es válido.")
        comment = comment.strip()
        if len(comment) > 1000:
            raise ValueError("El comentario no puede superar los 1.000 caracteres.")

        review_id = str(uuid.uuid4())
        now_text = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with connect_database() as connection:
            business = connection.execute(
                """
                SELECT businesses.id, businesses.name, businesses.owner_id,
                       users.email AS owner_email
                FROM businesses
                JOIN users ON users.id = businesses.owner_id
                WHERE businesses.id = ? AND businesses.status = 'active'
                """,
                (business_id,),
            ).fetchone()
            if not business:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró el local comercial."})
                return
            existing_review = connection.execute(
                """
                SELECT id
                FROM business_reviews
                WHERE business_id = ? AND customer_id = ?
                """,
                (business_id, viewer["id"]),
            ).fetchone()
            connection.execute(
                """
                INSERT INTO business_reviews
                  (id, business_id, customer_id, rating, comment, is_published, created_at)
                VALUES (?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT (business_id, customer_id) DO UPDATE SET
                  rating = excluded.rating,
                  comment = excluded.comment,
                  is_published = 1,
                  created_at = excluded.created_at
                """,
                (
                    review_id,
                    business_id,
                    viewer["id"],
                    rating,
                    comment,
                    now_text,
                ),
            )
            saved_review = connection.execute(
                """
                SELECT id, rating, comment, created_at
                FROM business_reviews
                WHERE business_id = ? AND customer_id = ?
                """,
                (business_id, viewer["id"]),
            ).fetchone()
            update_business_review_totals(connection, business_id)
            totals = business_review_totals(connection, business_id)

        notification_sent = False
        settings = password_reset_email_settings()
        if not settings:
            sys.stderr.write(
                "Aviso de reseña no enviado: configura las variables CIUDAD_SMTP_*.\n"
            )
        else:
            try:
                send_business_review_notification_email(
                    business["owner_email"],
                    business["name"],
                    viewer["full_name"],
                    rating,
                    comment,
                    settings,
                )
                notification_sent = True
            except (OSError, smtplib.SMTPException) as error:
                sys.stderr.write(
                    "No se pudo enviar el aviso de reseña para el local {}: {}\n".format(
                        business_id,
                        error,
                    )
                )

        self.send_json(
            HTTPStatus.OK if existing_review else HTTPStatus.CREATED,
            {
                "review": {
                    "id": saved_review["id"],
                    "rating": saved_review["rating"],
                    "comment": saved_review["comment"],
                    "createdAt": saved_review["created_at"],
                },
                "rating": totals["rating"],
                "reviewCount": totals["review_count"],
                "notification_sent": notification_sent,
            },
        )

    def handle_delete_business_review(self, business_id, review_id, user):
        with connect_database() as connection:
            review = connection.execute(
                """
                SELECT business_reviews.id, businesses.owner_id
                FROM business_reviews
                JOIN businesses ON businesses.id = business_reviews.business_id
                WHERE business_reviews.id = ? AND business_reviews.business_id = ?
                """,
                (review_id, business_id),
            ).fetchone()
            if not review:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró el comentario."})
                return
            if "admin" not in user["roles"] and review["owner_id"] != user["id"]:
                self.send_json(
                    HTTPStatus.FORBIDDEN,
                    {"error": "Solo el dueño del local o Administración puede eliminar este comentario."},
                )
                return
            connection.execute(
                "DELETE FROM business_reviews WHERE id = ?",
                (review_id,),
            )
            update_business_review_totals(connection, business_id)
            totals = business_review_totals(connection, business_id)
        self.send_json(
            HTTPStatus.OK,
            {
                "deleted": True,
                "rating": totals["rating"],
                "reviewCount": totals["review_count"],
            },
        )

    def handle_portal(self):
        cleanup_expired_stories()
        viewer = self.current_user()
        now_text = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with connect_database() as connection:
            site_mode = get_site_mode(connection)
            if site_mode == "paid":
                synchronize_membership_publications(connection)
            else:
                connection.execute(
                    """
                    UPDATE businesses
                    SET status = 'active', suspension_reason = ''
                    WHERE status = 'suspended' AND suspension_reason = 'plan_expired'
                    """
                )
            category_rows = connection.execute(
                """
                SELECT id, name, eyebrow, image_url, show_in_explore
                FROM categories
                WHERE is_active = 1
                ORDER BY sort_order, name
                """
            ).fetchall()
            business_rows = connection.execute(
                """
                SELECT businesses.*, categories.name AS category_name
                     , (SELECT COUNT(*) FROM stories
                        WHERE stories.business_id = businesses.id
                          AND stories.expires_at > ?) AS story_count
                FROM businesses
                JOIN categories ON categories.id = businesses.category_id
                WHERE businesses.status = 'active' AND categories.is_active = 1
                ORDER BY businesses.name
                """,
                (now_text,),
            ).fetchall()
            featured_rows = connection.execute(
                """
                SELECT businesses.*, categories.name AS category_name,
                       (SELECT COUNT(*) FROM stories
                        WHERE stories.business_id = businesses.id
                          AND stories.expires_at > ?) AS story_count,
                       EXISTS (
                         SELECT 1 FROM featured_events
                         WHERE featured_events.business_id = businesses.id
                           AND featured_events.status = 'active'
                           AND featured_events.expires_at > ?
                       ) AS has_active_featured_event
                FROM businesses
                JOIN categories ON categories.id = businesses.category_id
                WHERE categories.is_active = 1
                  AND (
                    (categories.id = 'eventos' AND businesses.status = 'active')
                    OR
                    (businesses.featured_by_admin = 1 AND (
                      businesses.status = 'active'
                      OR (businesses.status = 'suspended'
                          AND businesses.suspension_reason = 'plan_expired')
                    ))
                    OR (businesses.status = 'active' AND businesses.featured_by_owner = 1)
                    OR (
                      businesses.status = 'active'
                      AND EXISTS (
                        SELECT 1
                        FROM featured_publication_request_items items
                        JOIN featured_publication_requests requests
                          ON requests.id = items.request_id
                        WHERE items.business_id = businesses.id
                          AND requests.status = 'active'
                          AND requests.expires_at > ?
                      )
                    )
                    OR (
                      businesses.status = 'active'
                      AND EXISTS (
                        SELECT 1 FROM featured_events
                        WHERE featured_events.business_id = businesses.id
                          AND featured_events.status = 'active'
                          AND featured_events.expires_at > ?
                      )
                    )
                    OR (
                      businesses.status = 'active'
                      AND EXISTS (
                        SELECT 1 FROM stories
                        WHERE stories.business_id = businesses.id
                          AND stories.expires_at > ?
                      )
                    )
                    OR (
                      businesses.status = 'suspended'
                      AND businesses.suspension_reason = 'plan_expired'
                      AND EXISTS (
                        SELECT 1 FROM featured_events
                        WHERE featured_events.business_id = businesses.id
                          AND featured_events.status = 'active'
                          AND featured_events.expires_at > ?
                      )
                    )
                  )
                ORDER BY story_count DESC, businesses.featured_by_admin DESC,
                         businesses.updated_at DESC, businesses.name
                """,
                (now_text, now_text, now_text, now_text, now_text, now_text),
            ).fetchall()
            featured_shops = []
            for row in featured_rows:
                is_admin_featured = bool(row["featured_by_admin"])
                is_event_featured = bool(row["has_active_featured_event"])
                has_active_stories = bool(row["story_count"])
                if (
                    site_mode == "paid"
                    and not is_admin_featured
                    and not is_event_featured
                    and not has_active_stories
                ):
                    membership = get_client_membership(connection, row["owner_id"])
                    if not membership or not membership["is_paid"]:
                        continue
                featured_business = map_business(row, viewer)
                featured_business["hasActiveFeaturedEvent"] = is_event_featured
                featured_shops.append(featured_business)
            map_row = connection.execute(
                "SELECT value_json FROM site_settings WHERE key = 'map_reference'"
            ).fetchone()
            plans = connection.execute(
                """
                SELECT plans.id, plans.name, plans.description,
                       pricing_options.amount_clp, plans.max_businesses
                FROM plans
                JOIN pricing_options
                  ON pricing_options.plan_id = plans.id
                 AND pricing_options.price_type = 'plan'
                 AND pricing_options.duration_days = 30
                 AND pricing_options.is_active = 1
                WHERE plans.is_active = 1
                ORDER BY max_businesses
                """
            ).fetchall()
            featured_monthly_price = get_pricing_amount(
                connection, "featured_monthly", 30
            )
            superfeatured_banner_daily_price = get_pricing_amount(
                connection, "superfeatured_banner_day", 1
            )
            featured_event_options = connection.execute(
                """
                SELECT duration_days, amount_clp
                FROM pricing_options
                WHERE price_type = 'featured_event' AND is_active = 1
                ORDER BY duration_days
                """
            ).fetchall()
            event_flash_rows = connection.execute(
                """
                SELECT id, title, body, image_url, target_url,
                       duration_days, expires_at
                FROM event_flash_posts
                WHERE status = 'active' AND starts_at <= ? AND expires_at > ?
                ORDER BY created_at DESC
                """,
                (now_text, now_text),
            ).fetchall()
            connection.execute(
                """
                UPDATE superfeatured_banners
                SET status = 'expired', updated_at = CURRENT_TIMESTAMP
                WHERE status = 'active' AND expires_at <= ?
                """,
                (now_text,),
            )
            superfeatured_banner_rows = connection.execute(
                """
                SELECT id, title, image_url, thumbnail_url, target_url, created_at
                FROM superfeatured_banners
                WHERE status = 'active' AND starts_at <= ? AND expires_at > ?
                  AND (is_admin_created = 1 OR paid_at IS NOT NULL)
                ORDER BY created_at, id
                """,
                (now_text, now_text),
            ).fetchall()
            site_popup_rows = connection.execute(
                """
                SELECT id, title, image_url, thumbnail_url, created_at
                FROM site_popups
                ORDER BY display_order, id
                """
            ).fetchall()
            motion_media_rows = connection.execute(
                """
                SELECT id, media_type, media_url, target_url, title, created_at
                FROM motion_media
                ORDER BY created_at, id
                """
            ).fetchall()
        if not map_row:
            raise ValueError("No existe la configuración del mapa en la base local.")

        payload = {
            "categories": [
                {
                    "id": row["id"],
                    "name": row["name"],
                    "eyebrow": row["eyebrow"],
                    "image": row["image_url"],
                    "imageThumbnail": image_thumbnail_url(row["image_url"]),
                    "showInExplore": bool(row["show_in_explore"]),
                }
                for row in category_rows
            ],
            "shops": [map_business(row, viewer) for row in business_rows],
            "featuredShops": featured_shops,
            "eventFlashPosts": [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "body": row["body"],
                    "imageUrl": row["image_url"],
                    "targetUrl": row["target_url"],
                    "durationDays": row["duration_days"],
                    "expiresAt": row["expires_at"],
                }
                for row in event_flash_rows
            ],
            "motionMedia": [map_motion_media(row) for row in motion_media_rows],
            "superfeaturedBanners": [
                map_superfeatured_banner(row) for row in superfeatured_banner_rows
            ],
            "sitePopups": [
                {
                    "id": row["id"],
                    "title": row["title"],
                    "imageUrl": row["image_url"],
                    "thumbnailUrl": row["thumbnail_url"],
                    "createdAt": row["created_at"],
                }
                for row in site_popup_rows
            ],
            "featuredPricePerPublication": featured_monthly_price if site_mode == "paid" else 0,
            "superfeaturedBannerDailyPrice": superfeatured_banner_daily_price if site_mode == "paid" else 0,
            "featuredEventOptions": [
                {
                    "durationDays": row["duration_days"],
                    "label": FEATURED_EVENT_DURATIONS[row["duration_days"]],
                    "amountClp": row["amount_clp"],
                    "available": row["amount_clp"] > 0,
                }
                for row in featured_event_options
            ] if site_mode == "paid" else [],
            "plans": [dict(row) for row in plans] if site_mode == "paid" else [],
            "mapReference": json.loads(map_row["value_json"]),
            "googleMapsApiKey": os.environ.get("GOOGLE_MAPS_API_KEY", ""),
            "siteMode": site_mode,
        }
        self.send_json(HTTPStatus.OK, payload)

    def handle_indicators(self):
        global _indicator_cache, _indicator_cache_at
        now = time.monotonic()
        if _indicator_cache is not None and now - _indicator_cache_at < INDICATOR_CACHE_SECONDS:
            self.send_json(HTTPStatus.OK, {"indicators": _indicator_cache, "source": "mindicador.cl"})
            return

        request = Request(
            "https://mindicador.cl/api",
            headers={"Accept": "application/json", "User-Agent": "CiudadInteractiva/1.0"},
        )
        try:
            with urlopen(request, timeout=8) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("La fuente devolvió un formato inválido.")
            indicators = {}
            for name in ("dolar", "uf", "utm"):
                item = payload.get(name)
                value = item.get("valor") if isinstance(item, dict) else None
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise ValueError("La fuente devolvió un valor inválido para %s." % name)
                indicators[name] = value
        except (OSError, TypeError, ValueError) as error:
            self.send_json(
                HTTPStatus.BAD_GATEWAY,
                {"error": "No se pudieron consultar los valores de dólar, UF y UTM."},
            )
            sys.stderr.write("No se pudieron consultar indicadores en mindicador.cl: %s\n" % error)
            return

        _indicator_cache = indicators
        _indicator_cache_at = now
        self.send_json(HTTPStatus.OK, {"indicators": indicators, "source": "mindicador.cl"})

    def handle_mascot_fact(self):
        global _mascot_facts_cache
        global _mascot_facts_cache_at
        global _mascot_facts_attempt_at
        global _mascot_facts_checked_at
        global _mascot_facts_index

        with _mascot_facts_lock:
            now = time.monotonic()
            cache_is_fresh = (
                _mascot_facts_cache
                and now - _mascot_facts_cache_at < MASCOT_FACT_CACHE_SECONDS
            )
            if not cache_is_fresh:
                if (
                    _mascot_facts_attempt_at
                    and now - _mascot_facts_attempt_at < MASCOT_FACT_RETRY_SECONDS
                ):
                    self.send_json(
                        HTTPStatus.BAD_GATEWAY,
                        {"error": "Las fuentes oficiales no están disponibles para verificar información de Parral."},
                    )
                    return

                _mascot_facts_attempt_at = now
                try:
                    _mascot_facts_cache = fetch_parral_facts()
                except (OSError, UnicodeDecodeError, ValueError) as error:
                    sys.stderr.write("No se pudieron consultar fuentes oficiales para el personaje: %s\n" % error)
                    self.send_json(
                        HTTPStatus.BAD_GATEWAY,
                        {"error": "No se pudo verificar información de Parral en fuentes oficiales."},
                    )
                    return
                _mascot_facts_cache_at = now
                _mascot_facts_checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
                _mascot_facts_index = 0

            fact = dict(_mascot_facts_cache[_mascot_facts_index])
            fact["checkedAt"] = _mascot_facts_checked_at
            _mascot_facts_index = (_mascot_facts_index + 1) % len(_mascot_facts_cache)

        self.send_json(HTTPStatus.OK, {"fact": fact})

    def handle_news(self):
        global _news_cache
        global _news_cache_at
        global _news_attempt_at
        global _news_checked_at

        with _news_lock:
            now = time.monotonic()
            cache_is_fresh = _news_cache_at > 0 and now - _news_cache_at < NEWS_CACHE_SECONDS
            if not cache_is_fresh:
                if _news_attempt_at and now - _news_attempt_at < NEWS_RETRY_SECONDS:
                    self.send_json(
                        HTTPStatus.BAD_GATEWAY,
                        {
                            "error": "No se pudieron actualizar las noticias.",
                            "news": [],
                            "sourceUrl": NEWS_SOURCE_URL,
                        },
                    )
                    return

                _news_attempt_at = now
                try:
                    _news_cache = fetch_parral_news()
                except (OSError, UnicodeDecodeError, ValueError) as error:
                    sys.stderr.write("No se pudieron actualizar las noticias: %s\n" % error)
                    self.send_json(
                        HTTPStatus.BAD_GATEWAY,
                        {
                            "error": "No se pudieron actualizar las noticias.",
                            "news": [],
                            "sourceUrl": NEWS_SOURCE_URL,
                        },
                    )
                    return
                _news_cache_at = now
                _news_checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
                _news_attempt_at = 0.0

            news = _news_cache

        self.send_json(
            HTTPStatus.OK,
            {
                "news": news,
                "checkedAt": _news_checked_at,
                "sourceName": "Municipalidad de Parral",
                "sourceUrl": NEWS_SOURCE_URL,
            },
        )

    def handle_public_stories(self, path):
        business_id = unquote(path.removeprefix("/api/stories/"))
        if not business_id or "/" in business_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró el local."})
            return
        cleanup_expired_stories()
        now = datetime.now(timezone.utc)
        now_text = now.isoformat(timespec="seconds")
        daily_cutoff = (now - STORY_LIFETIME).isoformat(timespec="seconds")
        viewer = self.current_user()
        with connect_database() as connection:
            business = connection.execute(
                """
                SELECT businesses.id, businesses.name, businesses.owner_id FROM businesses
                JOIN categories ON categories.id = businesses.category_id
                WHERE businesses.id = ? AND businesses.status = 'active'
                  AND categories.is_active = 1
                """,
                (business_id,),
            ).fetchone()
            if not business:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró el local."})
                return
            story_rows = connection.execute(
                """
                SELECT id, business_id, owner_id, story_type, text_content, image_url,
                       audio_url, audio_name, created_at, expires_at
                FROM stories
                WHERE business_id = ? AND expires_at > ?
                ORDER BY created_at
                """,
                (business_id, now_text),
            ).fetchall()
            recent_story_count = connection.execute(
                """
                SELECT COUNT(*) FROM stories
                WHERE business_id = ? AND created_at >= ? AND expires_at > ?
                """,
                (business_id, daily_cutoff, now_text),
            ).fetchone()[0]
            can_add_story = False
            if viewer and "admin" in viewer["roles"]:
                can_add_story = True
            elif viewer and "publisher" in viewer["roles"] and business["owner_id"] == viewer["id"]:
                membership = get_client_membership(connection, viewer["id"])
                can_add_story = bool(membership and membership["is_paid"])
        self.send_json(
            HTTPStatus.OK,
            {
                "business_name": business["name"],
                "can_add_story": can_add_story,
                "stories_remaining_today": max(0, STORY_DAILY_LIMIT - recent_story_count),
                "stories": [
                    {**serialize_story(row), "can_delete": bool(
                        viewer and (
                            "admin" in viewer["roles"]
                            or ("publisher" in viewer["roles"] and row["owner_id"] == viewer["id"])
                        )
                    )}
                    for row in story_rows
                ],
            },
        )

    def handle_admin_stories(self, path):
        business_id = unquote(path.removeprefix("/api/admin/stories/"))
        if not business_id or "/" in business_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró el local."})
            return
        cleanup_expired_stories()
        now = datetime.now(timezone.utc)
        now_text = now.isoformat(timespec="seconds")
        daily_cutoff = (now - STORY_LIFETIME).isoformat(timespec="seconds")
        with connect_database() as connection:
            business = connection.execute(
                """
                SELECT id, name FROM businesses
                WHERE id = ? AND status != 'archived'
                """,
                (business_id,),
            ).fetchone()
            if not business:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró el local."})
                return
            story_rows = connection.execute(
                """
                SELECT id, business_id, owner_id, story_type, text_content, image_url,
                       audio_url, audio_name, created_at, expires_at
                FROM stories
                WHERE business_id = ? AND expires_at > ?
                ORDER BY created_at
                """,
                (business_id, now_text),
            ).fetchall()
            recent_story_count = connection.execute(
                """
                SELECT COUNT(*) FROM stories
                WHERE business_id = ? AND created_at >= ? AND expires_at > ?
                """,
                (business_id, daily_cutoff, now_text),
            ).fetchone()[0]
        self.send_json(
            HTTPStatus.OK,
            {
                "business_name": business["name"],
                "stories": [{**serialize_story(row), "can_delete": True} for row in story_rows],
                "stories_remaining_today": max(0, STORY_DAILY_LIMIT - recent_story_count),
            },
        )

    def handle_session(self):
        user = self.current_user()
        if not user:
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "No hay una sesión iniciada."})
            return
        self.send_json(HTTPStatus.OK, {"user": user})

    def handle_account(self):
        user = self.require_publisher()
        if not user:
            return
        cleanup_expired_stories()
        now_text = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with connect_database() as connection:
            site_mode = get_site_mode(connection)
            if site_mode == "paid":
                synchronize_membership_publications(connection, user["id"])
            else:
                connection.execute(
                    """
                    UPDATE businesses
                    SET status = 'active', suspension_reason = ''
                    WHERE owner_id = ? AND status = 'suspended'
                      AND suspension_reason = 'plan_expired'
                    """,
                    (user["id"],),
                )
            client = connection.execute(
                "SELECT id, full_name, email, phone, address FROM users WHERE id = ? AND is_active = 1",
                (user["id"],),
            ).fetchone()
            membership = get_client_membership(connection, user["id"])
            pending_plan_request = connection.execute(
                """
                SELECT client_plan_requests.plan_id, plans.name AS plan_name,
                       client_plan_requests.quoted_plan_amount_clp AS amount_clp,
                       client_plan_requests.quoted_featured_unit_price_clp,
                       client_plan_requests.quoted_plan_amount_clp
                         + client_plan_requests.featured_slots
                         * client_plan_requests.quoted_featured_unit_price_clp
                           AS total_amount_clp,
                       plans.max_businesses,
                       client_plan_requests.featured_slots,
                       client_plan_requests.created_at
                FROM client_plan_requests
                JOIN plans ON plans.id = client_plan_requests.plan_id
                WHERE client_plan_requests.client_id = ?
                """,
                (user["id"],),
            ).fetchone()
            businesses = connection.execute(
                """
                SELECT businesses.*, categories.name AS category_name
                FROM businesses
                JOIN categories ON categories.id = businesses.category_id
                WHERE businesses.owner_id = ? AND businesses.status != 'archived'
                ORDER BY businesses.created_at
                """,
                (user["id"],),
            ).fetchall()
            business_count = len(businesses)
            if site_mode == "free":
                membership = {
                    "id": "free",
                    "name": "Gratuito",
                    "amount_clp": 0,
                    "billing_period": "month",
                    "max_businesses": max(1, business_count),
                    "featured_slots": 0,
                    "quoted_featured_unit_price_clp": 0,
                    "is_paid": True,
                    "paid_at": "",
                    "expires_on": "",
                    "days_remaining": None,
                }
            featured_promotion_rows = connection.execute(
                """
                SELECT items.business_id, requests.status, requests.expires_at
                FROM featured_publication_request_items items
                JOIN featured_publication_requests requests
                  ON requests.id = items.request_id
                WHERE requests.owner_id = ?
                  AND (
                    requests.status = 'pending'
                    OR (requests.status = 'active' AND requests.expires_at > ?)
                  )
                ORDER BY requests.created_at DESC
                """,
                (user["id"], now_text),
            ).fetchall()
            connection.execute(
                """
                UPDATE superfeatured_banners
                SET status = 'expired', updated_at = CURRENT_TIMESTAMP
                WHERE status = 'active' AND expires_at <= ?
                """,
                (now_text,),
            )
            superfeatured_banners = connection.execute(
                """
                SELECT id, title, brief, duration_days, daily_rate_clp, amount_clp,
                       content_mode, is_admin_created, status, paid_at, starts_at, expires_at,
                       created_at
                FROM superfeatured_banners
                WHERE owner_id = ?
                ORDER BY created_at DESC
                """,
                (user["id"],),
            ).fetchall()
            superfeatured_banner_daily_price = get_pricing_amount(
                connection, "superfeatured_banner_day", 1
            )
            featured_promotions = {}
            for promotion in featured_promotion_rows:
                featured_promotions.setdefault(promotion["business_id"], promotion)
            featured_monthly_price = get_pricing_amount(
                connection, "featured_monthly", 30
            )
            featured_event_options = connection.execute(
                """
                SELECT duration_days, amount_clp
                FROM pricing_options
                WHERE price_type = 'featured_event' AND is_active = 1
                ORDER BY duration_days
                """
            ).fetchall()
            available_plans = connection.execute(
                """
                SELECT plans.id, plans.name, plans.description,
                       pricing_options.amount_clp, plans.max_businesses
                FROM plans
                JOIN pricing_options
                  ON pricing_options.plan_id = plans.id
                 AND pricing_options.price_type = 'plan'
                 AND pricing_options.duration_days = 30
                 AND pricing_options.is_active = 1
                WHERE plans.is_active = 1
                ORDER BY plans.max_businesses
                """
            ).fetchall()
            story_rows = connection.execute(
                """
                SELECT id, business_id, story_type, text_content, image_url,
                       audio_url, audio_name, created_at, expires_at
                FROM stories
                WHERE owner_id = ? AND expires_at > ?
                ORDER BY created_at DESC
                """,
                (user["id"], now_text),
            ).fetchall()
        self.send_json(
            HTTPStatus.OK,
            {
                "client": {
                    "id": client["id"],
                    "full_name": client["full_name"],
                    "email": client["email"],
                    "phone": client["phone"] or "",
                    "address": client["address"] or "",
                },
                "plan": (
                    {
                        key: membership[key]
                        for key in (
                            "id", "name", "amount_clp", "billing_period",
                            "max_businesses", "featured_slots",
                            "quoted_featured_unit_price_clp"
                        )
                    }
                    if membership else None
                ),
                "featured_price_per_publication": (
                    featured_monthly_price if site_mode == "paid" else 0
                ),
                "available_plans": [dict(row) for row in available_plans] if site_mode == "paid" else [],
                "pending_plan_request": (
                    dict(pending_plan_request)
                    if pending_plan_request and site_mode == "paid"
                    else None
                ),
                "featured_event_options": [
                    {
                        "duration_days": row["duration_days"],
                        "label": FEATURED_EVENT_DURATIONS[row["duration_days"]],
                        "amount_clp": row["amount_clp"],
                        "available": row["amount_clp"] > 0,
                    }
                    for row in featured_event_options
                ] if site_mode == "paid" else [],
                "superfeatured_banner_daily_price": (
                    superfeatured_banner_daily_price if site_mode == "paid" else 0
                ),
                "superfeatured_banners": (
                    [dict(row) for row in superfeatured_banners]
                    if site_mode == "paid"
                    else []
                ),
                "membership": {
                    "is_paid": membership["is_paid"],
                    "paid_at": membership["paid_at"],
                    "expires_on": membership["expires_on"],
                    "days_remaining": membership["days_remaining"],
                } if membership else None,
                "can_request_plan_renewal": bool(
                    site_mode == "paid"
                    and (
                        membership is None
                        or can_request_plan_renewal(membership)
                    )
                ),
                "is_paid": bool(
                    site_mode == "free"
                    or (membership and membership["is_paid"])
                ),
                "can_publish": bool(
                    (
                        site_mode == "free"
                        and business_count < 1
                    )
                    or (
                        site_mode == "paid"
                        and membership
                        and membership["is_paid"]
                        and business_count < membership["max_businesses"]
                    )
                ),
                "business_limit": (
                    max(1, business_count)
                    if site_mode == "free"
                    else membership["max_businesses"] if membership else 0
                ),
                "business_count": business_count,
                "site_mode": site_mode,
                "stories": [serialize_story(row) for row in story_rows],
                "publications": [
                    {
                        **map_business(row),
                        "slug": row["slug"],
                        "status": row["status"],
                        "suspension_reason": row["suspension_reason"],
                        "latitude": row["latitude"],
                        "longitude": row["longitude"],
                        "photos": json.loads(row["gallery_urls_json"] or "[]"),
                        "socials": json.loads(row["social_links_json"] or "{}"),
                        "paid_featured_status": (
                            featured_promotions[row["id"]]["status"]
                            if row["id"] in featured_promotions else ""
                        ),
                        "paid_featured_expires_at": (
                            featured_promotions[row["id"]]["expires_at"]
                            if row["id"] in featured_promotions else ""
                        ),
                    }
                    for row in businesses
                ],
            },
        )

    def handle_request_plan_renewal(self, user):
        payload = self.read_json()
        plan_id = payload.get("plan_id", "")
        if not isinstance(plan_id, str) or not plan_id:
            raise ValueError("Selecciona un plan mensual para renovar.")

        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            membership = get_client_membership(connection, user["id"])
            if membership and not can_request_plan_renewal(membership):
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {
                        "error": (
                            "Podrás renovar o cambiar tu plan desde un día antes del vencimiento. "
                            "La opción también seguirá disponible después de vencer."
                        )
                    },
                )
                return
            plan = connection.execute(
                """
                SELECT id, name, max_businesses
                FROM plans WHERE id = ? AND is_active = 1
                """,
                (plan_id,),
            ).fetchone()
            if not plan:
                raise ValueError("El plan seleccionado no está disponible.")
            business_count = connection.execute(
                """
                SELECT COUNT(*) FROM businesses
                WHERE owner_id = ? AND status != 'archived'
                """,
                (user["id"],),
            ).fetchone()[0]
            if business_count > plan["max_businesses"]:
                raise ValueError(
                    "Este plan admite {} publicaciones, pero ya tienes {}. "
                    "Elimina una publicación o selecciona un plan con más cupos.".format(
                        plan["max_businesses"], business_count
                    )
                )
            featured_slots = validate_featured_slots(
                payload.get("featured_slots", 0),
                plan["max_businesses"],
            )
            plan_amount = get_pricing_amount(
                connection, "plan", 30, plan_id
            )
            featured_unit_price = get_pricing_amount(
                connection, "featured_monthly", 30
            )
            connection.execute(
                """
                INSERT INTO client_plan_requests (
                  id, client_id, plan_id, featured_slots,
                  quoted_plan_amount_clp, quoted_featured_unit_price_clp
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(client_id) DO UPDATE SET
                  id = excluded.id,
                  plan_id = excluded.plan_id,
                  featured_slots = excluded.featured_slots,
                  quoted_plan_amount_clp = excluded.quoted_plan_amount_clp,
                  quoted_featured_unit_price_clp = excluded.quoted_featured_unit_price_clp,
                  created_at = CURRENT_TIMESTAMP
                """,
                (
                    str(uuid.uuid4()),
                    user["id"],
                    plan_id,
                    featured_slots,
                    plan_amount,
                    featured_unit_price,
                ),
            )
        self.send_json(
            HTTPStatus.CREATED,
            {
                "plan_id": plan_id,
                "featured_slots": featured_slots,
                "amount_clp": plan_amount,
                "featured_unit_price_clp": featured_unit_price,
                "total_amount_clp": plan_amount + featured_slots * featured_unit_price,
            },
        )

    def handle_update_featured_publications(self, user):
        payload = self.read_json()
        business_ids = payload.get("business_ids")
        if not isinstance(business_ids, list) or any(
            not isinstance(business_id, str) or not business_id
            for business_id in business_ids
        ):
            raise ValueError("Selecciona publicaciones válidas para Destacados.")
        if len(set(business_ids)) != len(business_ids):
            raise ValueError("No repitas la misma publicación.")

        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            membership = get_client_membership(connection, user["id"])
            if not membership or not membership["is_paid"]:
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {"error": "Necesitas un plan pagado y vigente para usar tus cupos Destacados."},
                )
                return
            if len(business_ids) > membership["featured_slots"]:
                raise ValueError(
                    "Tu plan vigente incluye hasta {} publicaciones Destacadas.".format(
                        membership["featured_slots"]
                    )
                )
            if business_ids:
                placeholders = ",".join("?" for _ in business_ids)
                owned_count = connection.execute(
                    """
                    SELECT COUNT(*) FROM businesses
                    WHERE owner_id = ? AND status = 'active'
                      AND id IN ({})
                    """.format(placeholders),
                    (user["id"], *business_ids),
                ).fetchone()[0]
                if owned_count != len(business_ids):
                    raise ValueError(
                        "Solo puedes destacar publicaciones activas de tu cuenta."
                    )
            connection.execute(
                """
                UPDATE businesses SET featured_by_owner = 0
                WHERE owner_id = ?
                """,
                (user["id"],),
            )
            if business_ids:
                placeholders = ",".join("?" for _ in business_ids)
                connection.execute(
                    """
                    UPDATE businesses SET featured_by_owner = 1
                    WHERE owner_id = ? AND status = 'active' AND id IN ({})
                    """.format(placeholders),
                    (user["id"], *business_ids),
                )
        self.send_json(
            HTTPStatus.OK,
            {"featured_business_ids": business_ids},
        )

    def handle_create_featured_publication_request(self, user):
        payload = self.read_json()
        business_ids = payload.get("business_ids")
        if not isinstance(business_ids, list) or not business_ids:
            raise ValueError("Selecciona al menos una publicación para promocionar.")
        if any(not isinstance(business_id, str) or not business_id for business_id in business_ids):
            raise ValueError("La selección de publicaciones no es válida.")
        if len(set(business_ids)) != len(business_ids):
            raise ValueError("No repitas la misma publicación.")

        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            membership = get_client_membership(connection, user["id"])
            if not membership or not membership["is_paid"]:
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {"error": "Necesitas un plan mensual pagado y vigente para promocionar publicaciones."},
                )
                return
            if len(business_ids) > membership["max_businesses"]:
                raise ValueError(
                    "Tu plan permite promocionar hasta {} publicaciones.".format(
                        membership["max_businesses"]
                    )
                )

            placeholders = ",".join("?" for _ in business_ids)
            owned_count = connection.execute(
                """
                SELECT COUNT(*) FROM businesses
                WHERE owner_id = ? AND status = 'active'
                  AND id IN ({})
                """.format(placeholders),
                (user["id"], *business_ids),
            ).fetchone()[0]
            if owned_count != len(business_ids):
                raise ValueError("Solo puedes promocionar publicaciones activas de tu cuenta.")

            now_text = datetime.now(timezone.utc).isoformat(timespec="seconds")
            existing_count = connection.execute(
                """
                SELECT COUNT(DISTINCT items.business_id)
                FROM featured_publication_request_items items
                JOIN featured_publication_requests requests
                  ON requests.id = items.request_id
                WHERE requests.owner_id = ?
                  AND items.business_id IN ({})
                  AND (
                    requests.status = 'pending'
                    OR (requests.status = 'active' AND requests.expires_at > ?)
                  )
                """.format(placeholders),
                (user["id"], *business_ids, now_text),
            ).fetchone()[0]
            if existing_count:
                raise ValueError(
                    "Una o más publicaciones ya tienen una promoción pendiente o vigente."
                )

            unit_price = get_pricing_amount(connection, "featured_monthly", 30)
            if unit_price <= 0:
                raise ValueError("La promoción mensual no está disponible actualmente.")
            amount = unit_price * len(business_ids)
            request_id = str(uuid.uuid4())
            connection.execute(
                """
                INSERT INTO featured_publication_requests (
                  id, owner_id, amount_clp, unit_price_clp, status
                )
                VALUES (?, ?, ?, ?, 'pending')
                """,
                (request_id, user["id"], amount, unit_price),
            )
            connection.executemany(
                """
                INSERT INTO featured_publication_request_items (request_id, business_id)
                VALUES (?, ?)
                """,
                [(request_id, business_id) for business_id in business_ids],
            )

        self.send_json(
            HTTPStatus.CREATED,
            {
                "request_id": request_id,
                "business_ids": business_ids,
                "count": len(business_ids),
                "unit_price_clp": unit_price,
                "amount_clp": amount,
                "status": "pending",
            },
        )

    def handle_admin_featured_publications(self):
        with connect_database() as connection:
            rows = connection.execute(
                """
                SELECT requests.id, requests.owner_id, requests.amount_clp,
                       requests.unit_price_clp, requests.created_at,
                       users.full_name AS client_name, users.email AS client_email,
                       COUNT(items.business_id) AS publication_count,
                       GROUP_CONCAT(businesses.name, ', ') AS business_names,
                       GROUP_CONCAT(items.business_id, ',') AS business_ids
                FROM featured_publication_requests requests
                JOIN users ON users.id = requests.owner_id
                JOIN featured_publication_request_items items
                  ON items.request_id = requests.id
                JOIN businesses ON businesses.id = items.business_id
                WHERE requests.status = 'pending'
                GROUP BY requests.id
                ORDER BY requests.created_at
                """
            ).fetchall()
        self.send_json(HTTPStatus.OK, {"requests": [dict(row) for row in rows]})

    def handle_confirm_featured_publications(self, path):
        request_id = unquote(
            path[len("/api/admin/featured-publications/"):-len("/confirm")]
        )
        if not request_id or "/" in request_id:
            self.send_json(
                HTTPStatus.NOT_FOUND,
                {"error": "Solicitud de promoción no encontrada."},
            )
            return
        payload = self.read_json()
        payment_method = payload.get("payment_method", "virtual")
        paid_at = payload.get("paid_at")
        if payment_method not in {"virtual", "cash"}:
            raise ValueError("Selecciona pago virtual o en efectivo.")
        if paid_at is None:
            paid_date = datetime.now(timezone.utc)
        else:
            if not isinstance(paid_at, str):
                raise ValueError("La fecha de pago no es válida.")
            try:
                paid_date = datetime.strptime(paid_at, "%Y-%m-%d").replace(
                    tzinfo=timezone.utc
                )
            except ValueError as error:
                raise ValueError("La fecha de pago debe tener formato AAAA-MM-DD.") from error
            if paid_date.date() > datetime.now(timezone.utc).date():
                raise ValueError("La fecha de pago no puede estar en el futuro.")

        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            request_row = connection.execute(
                """
                SELECT owner_id, amount_clp, unit_price_clp
                FROM featured_publication_requests
                WHERE id = ? AND status = 'pending'
                """,
                (request_id,),
            ).fetchone()
            if not request_row:
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {"error": "La solicitud ya fue procesada o no existe."},
                )
                return
            publication_count = connection.execute(
                """
                SELECT COUNT(*) FROM featured_publication_request_items
                WHERE request_id = ?
                """,
                (request_id,),
            ).fetchone()[0]
            if publication_count < 1:
                raise ValueError("La solicitud no tiene publicaciones seleccionadas.")

            paid_at_text = paid_date.isoformat(timespec="seconds")
            expires_at = add_one_month(paid_date).isoformat(timespec="seconds")
            connection.execute(
                """
                UPDATE featured_publication_requests
                SET status = 'active', paid_at = ?, expires_at = ?
                WHERE id = ? AND status = 'pending'
                """,
                (paid_at_text, expires_at, request_id),
            )
            connection.execute(
                """
                INSERT INTO payments (
                  id, owner_id, featured_publication_request_id, amount_clp,
                  status, payment_method, featured_slots, featured_unit_price_clp,
                  paid_at
                )
                VALUES (?, ?, ?, ?, 'approved', ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()), request_row["owner_id"], request_id,
                    request_row["amount_clp"], payment_method, publication_count,
                    request_row["unit_price_clp"], paid_at_text,
                ),
            )

        self.send_json(
            HTTPStatus.OK,
            {
                "request_id": request_id,
                "status": "active",
                "expires_at": expires_at,
            },
        )

    def handle_admin_pricing(self):
        with connect_database() as connection:
            site_mode = get_site_mode(connection)
            rows = connection.execute(
                """
                SELECT pricing_options.id, pricing_options.price_type,
                       pricing_options.plan_id, plans.name AS plan_name,
                       pricing_options.duration_days, pricing_options.amount_clp
                FROM pricing_options
                LEFT JOIN plans ON plans.id = pricing_options.plan_id
                WHERE pricing_options.is_active = 1
                ORDER BY pricing_options.price_type, pricing_options.duration_days,
                         plans.max_businesses
                """
            ).fetchall()
        self.send_json(
            HTTPStatus.OK,
            {"prices": [dict(row) for row in rows], "site_mode": site_mode},
        )

    def handle_update_admin_pricing(self):
        payload = self.read_json()
        prices = payload.get("prices")
        site_mode = payload.get("site_mode")
        allowed_types = {
            "plan",
            "featured_monthly",
            "featured_event",
            "superfeatured_banner_day",
        }
        valid_durations = set(FEATURED_EVENT_DURATIONS)
        if prices is not None and (not isinstance(prices, list) or not prices):
            raise ValueError("Incluye al menos un precio para actualizar.")
        if site_mode is not None and site_mode not in {"free", "paid"}:
            raise ValueError("Selecciona si el sitio funcionará en modo gratuito o de pago.")
        if prices is None and site_mode is None:
            raise ValueError("Indica qué configuración deseas guardar.")
        normalized = []
        seen = set()
        with connect_database() as connection:
            for entry in prices or []:
                if not isinstance(entry, dict):
                    raise ValueError("Formato de precio inválido.")
                price_type = entry.get("price_type")
                plan_id = entry.get("plan_id", "")
                duration_days = entry.get("duration_days")
                amount_clp = entry.get("amount_clp")
                if (
                    price_type not in allowed_types
                    or not isinstance(plan_id, str)
                    or (price_type == "plan" and not plan_id)
                    or (price_type != "plan" and plan_id)
                    or type(duration_days) is not int
                    or (price_type == "plan" and duration_days != 30)
                    or (price_type == "featured_monthly" and duration_days != 30)
                    or (price_type == "featured_event" and duration_days not in valid_durations)
                    or (price_type == "superfeatured_banner_day" and duration_days != 1)
                    or type(amount_clp) is not int
                    or amount_clp < 0
                    or amount_clp > 100000000
                ):
                    raise ValueError("Uno de los precios contiene datos inválidos.")
                if price_type == "plan" and not connection.execute(
                    "SELECT 1 FROM plans WHERE id = ? AND is_active = 1", (plan_id,)
                ).fetchone():
                    raise ValueError("El plan del precio no está disponible.")
                key = (price_type, plan_id, duration_days)
                if key in seen:
                    raise ValueError("No repitas la misma opción de precio.")
                seen.add(key)
                normalized.append((str(uuid.uuid4()), *key, amount_clp))
            connection.execute("BEGIN IMMEDIATE")
            if normalized:
                connection.executemany(
                    """
                    INSERT INTO pricing_options (
                      id, price_type, plan_id, duration_days, amount_clp, is_active
                    )
                    VALUES (?, ?, ?, ?, ?, 1)
                    ON CONFLICT(price_type, plan_id, duration_days) DO UPDATE SET
                      amount_clp = excluded.amount_clp,
                      is_active = 1,
                      updated_at = CURRENT_TIMESTAMP
                    """,
                    normalized,
                )
            if site_mode is not None:
                connection.execute(
                    """
                    INSERT INTO site_settings (key, value_json)
                    VALUES ('site_mode', ?)
                    ON CONFLICT(key) DO UPDATE SET
                      value_json = excluded.value_json,
                      updated_at = CURRENT_TIMESTAMP
                    """,
                    (json.dumps({"mode": site_mode}),),
                )
            saved_site_mode = get_site_mode(connection)
        self.send_json(
            HTTPStatus.OK,
            {"updated": len(normalized), "site_mode": saved_site_mode},
        )

    def handle_request_featured_event(self, user):
        payload = self.read_json()
        business_id = payload.get("business_id", "")
        duration_days = payload.get("duration_days")
        if not isinstance(business_id, str) or not business_id:
            raise ValueError("Selecciona una publicación.")
        if type(duration_days) is not int or duration_days not in FEATURED_EVENT_DURATIONS:
            raise ValueError("Selecciona uno de los períodos de Destacados disponibles.")
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            business = connection.execute(
                """
                SELECT id FROM businesses
                WHERE id = ? AND owner_id = ?
                  AND (status = 'active' OR
                       (status = 'suspended' AND suspension_reason = 'plan_expired'))
                """,
                (business_id, user["id"]),
            ).fetchone()
            if not business:
                raise ValueError("Solo puedes destacar una publicación vigente de tu cuenta.")
            amount_clp = get_pricing_amount(
                connection, "featured_event", duration_days
            )
            if amount_clp <= 0:
                raise ValueError("Este período de destacado no está disponible actualmente.")
            event_id = str(uuid.uuid4())
            connection.execute(
                """
                INSERT INTO featured_events (
                  id, owner_id, business_id, duration_days, amount_clp, status
                )
                VALUES (?, ?, ?, ?, ?, 'pending')
                """,
                (event_id, user["id"], business_id, duration_days, amount_clp),
            )
        self.send_json(
            HTTPStatus.CREATED,
            {
                "event_id": event_id,
                "duration_days": duration_days,
                "amount_clp": amount_clp,
                "status": "pending",
            },
        )

    def handle_request_superfeatured_banner(self, user):
        payload = self.read_json()
        duration_days = payload.get("duration_days")
        title = payload.get("title", "")
        brief = payload.get("brief", "")
        target_url = validate_motion_target_url(payload.get("target_url", ""))
        content_mode = payload.get("content_mode", "admin")
        if type(duration_days) is not int or not 1 <= duration_days <= SUPERFEATURED_MAX_DURATION_DAYS:
            raise ValueError("Indica una cantidad válida de días para el banner.")
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 120:
            raise ValueError("Indica qué quieres promocionar (máximo 120 caracteres).")
        if content_mode not in {"admin", "customer"}:
            raise ValueError("Selecciona quién preparará el banner.")
        if (
            not isinstance(brief, str)
            or len(brief.strip()) > 1000
            or (content_mode == "admin" and not brief.strip())
        ):
            raise ValueError("Describe el contenido del banner en hasta 1000 caracteres.")
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            daily_rate = get_pricing_amount(
                connection, "superfeatured_banner_day", 1
            )
            amount = daily_rate * duration_days
            if daily_rate <= 0 or amount > 100000000:
                raise ValueError("El banner superdestacado no está disponible para ese período.")
            banner_id = str(uuid.uuid4())
            connection.execute(
                """
                INSERT INTO superfeatured_banners (
                  id, owner_id, title, brief, target_url, duration_days,
                  daily_rate_clp, amount_clp, content_mode, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending_payment')
                """,
                (
                    banner_id,
                    user["id"],
                    title.strip(),
                    brief.strip(),
                    target_url,
                    duration_days,
                    daily_rate,
                    amount,
                    content_mode,
                ),
            )
        self.send_json(
            HTTPStatus.CREATED,
            {
                "banner_id": banner_id,
                "duration_days": duration_days,
                "daily_rate_clp": daily_rate,
                "amount_clp": amount,
                "status": "pending_payment",
            },
        )

    def handle_admin_superfeatured_banners(self):
        now_text = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with connect_database() as connection:
            connection.execute(
                """
                UPDATE superfeatured_banners
                SET status = 'expired', updated_at = CURRENT_TIMESTAMP
                WHERE status = 'active' AND expires_at <= ?
                """,
                (now_text,),
            )
            rows = connection.execute(
                """
                SELECT banners.*, users.full_name AS client_name,
                       users.email AS client_email
                FROM superfeatured_banners banners
                JOIN users ON users.id = banners.owner_id
                ORDER BY CASE banners.status
                           WHEN 'pending_payment' THEN 0
                           WHEN 'pending_design' THEN 1
                           WHEN 'pending_review' THEN 2
                           WHEN 'active' THEN 3
                           ELSE 4
                         END,
                         banners.created_at DESC
                """
            ).fetchall()
        self.send_json(
            HTTPStatus.OK,
            {"banners": [dict(row) for row in rows], "maxFileSize": 10 * 1024 * 1024},
        )

    def handle_create_admin_superfeatured_banner(self, user):
        payload = self.read_json()
        title = payload.get("title", "")
        brief = payload.get("brief", "")
        duration_days = payload.get("duration_days")
        target_url = validate_motion_target_url(payload.get("target_url", ""))
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 120:
            raise ValueError("Indica un título de hasta 120 caracteres.")
        if not isinstance(brief, str) or len(brief) > 1000:
            raise ValueError("La descripción no puede superar 1000 caracteres.")
        if type(duration_days) is not int or not 1 <= duration_days <= SUPERFEATURED_MAX_DURATION_DAYS:
            raise ValueError("Indica una cantidad válida de días para el banner.")
        banner_id = str(uuid.uuid4())
        with connect_database() as connection:
            connection.execute(
                """
                INSERT INTO superfeatured_banners (
                  id, owner_id, title, brief, target_url, duration_days,
                  daily_rate_clp, amount_clp, is_admin_created, status
                )
                VALUES (?, ?, ?, ?, ?, ?, 0, 0, 1, 'pending_design')
                """,
                (
                    banner_id,
                    user["id"],
                    title.strip(),
                    brief.strip(),
                    target_url,
                    duration_days,
                ),
            )
        self.send_json(
            HTTPStatus.CREATED,
            {"banner_id": banner_id, "status": "pending_design"},
        )

    def handle_confirm_superfeatured_banner(self, path):
        banner_id = unquote(
            path[len("/api/admin/superfeatured-banners/"):-len("/confirm")]
        )
        if not banner_id or "/" in banner_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Banner no encontrado."})
            return
        payload = self.read_json()
        payment_method = payload.get("payment_method", "virtual")
        paid_at = payload.get("paid_at")
        if payment_method not in {"virtual", "cash"}:
            raise ValueError("Selecciona pago virtual o en efectivo.")
        if paid_at is None:
            paid_date = datetime.now(timezone.utc)
        else:
            if not isinstance(paid_at, str):
                raise ValueError("La fecha de pago no es válida.")
            try:
                paid_date = datetime.strptime(paid_at, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except ValueError as error:
                raise ValueError("La fecha de pago debe tener formato AAAA-MM-DD.") from error
            if paid_date.date() > datetime.now(timezone.utc).date():
                raise ValueError("La fecha de pago no puede estar en el futuro.")

        paid_at_text = paid_date.isoformat(timespec="seconds")
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            banner = connection.execute(
                """
                SELECT owner_id, amount_clp
                FROM superfeatured_banners
                WHERE id = ? AND is_admin_created = 0 AND status = 'pending_payment'
                """,
                (banner_id,),
            ).fetchone()
            if not banner:
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {"error": "La solicitud ya fue procesada o no existe."},
                )
                return
            connection.execute(
                """
                UPDATE superfeatured_banners
                SET paid_at = ?, status = 'pending_design',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND status = 'pending_payment'
                """,
                (paid_at_text, banner_id),
            )
            connection.execute(
                """
                INSERT INTO payments (
                  id, owner_id, superfeatured_banner_id, amount_clp,
                  status, payment_method, paid_at
                )
                VALUES (?, ?, ?, ?, 'approved', ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    banner["owner_id"],
                    banner_id,
                    banner["amount_clp"],
                    payment_method,
                    paid_at_text,
                ),
            )
        self.send_json(
            HTTPStatus.OK,
            {"banner_id": banner_id, "status": "pending_design"},
        )

    def handle_upload_superfeatured_banner(self, path, user=None):
        prefix = (
            "/api/account/superfeatured-banners/"
            if user else "/api/admin/superfeatured-banners/"
        )
        banner_id = unquote(path[len(prefix):-len("/upload")])
        if not banner_id or "/" in banner_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Banner no encontrado."})
            return
        extension, image_data = self.read_image_upload(allow_gif=True)
        width, height = image_dimensions(image_data, extension)
        if width != height:
            raise ValueError("El banner debe ser cuadrado, con proporción 1:1.")
        extension, image_data, thumbnail_data = process_image_upload(extension, image_data)
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            banner = connection.execute(
                """
                SELECT owner_id, content_mode, is_admin_created, paid_at
                FROM superfeatured_banners
                WHERE id = ? AND status = 'pending_design'
                """,
                (banner_id,),
            ).fetchone()
            allowed_content_mode = (
                banner
                and (
                    (
                        user
                        and banner["owner_id"] == user["id"]
                        and banner["content_mode"] == "customer"
                        and banner["paid_at"]
                    )
                    or (
                        not user
                        and (
                            banner["is_admin_created"]
                            or (banner["content_mode"] == "admin" and banner["paid_at"])
                        )
                    )
                )
            )
            if not allowed_content_mode:
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {"error": "Este banner no está pagado, no te pertenece o ya fue procesado."},
                )
                return
            media_url, thumbnail_url = store_image_upload(
                "motion", extension, image_data, thumbnail_data
            )
            try:
                result = connection.execute(
                    """
                    UPDATE superfeatured_banners
                    SET image_url = ?, thumbnail_url = ?, status = 'pending_review',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND status = 'pending_design'
                    """,
                    (media_url, thumbnail_url, banner_id),
                )
                if result.rowcount != 1:
                    raise ValueError("El banner ya fue procesado por otra solicitud.")
            except (sqlite3.Error, OSError, ValueError, TypeError):
                media_path = ROOT / media_url.lstrip("/")
                thumbnail_path = ROOT / thumbnail_url.lstrip("/")
                if media_path.is_file():
                    media_path.unlink()
                if thumbnail_path.is_file():
                    thumbnail_path.unlink()
                raise
        self.send_json(
            HTTPStatus.OK,
            {
                "banner_id": banner_id,
                "status": "pending_review",
                "image_url": media_url,
                "thumbnail_url": thumbnail_url,
            },
        )

    def handle_approve_superfeatured_banner(self, path):
        banner_id = unquote(
            path[len("/api/admin/superfeatured-banners/"):-len("/approve")]
        )
        if not banner_id or "/" in banner_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Banner no encontrado."})
            return
        now = datetime.now(timezone.utc)
        now_text = now.isoformat(timespec="seconds")
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            banner = connection.execute(
                """
                SELECT duration_days, is_admin_created, paid_at
                FROM superfeatured_banners
                WHERE id = ? AND status = 'pending_review' AND image_url != ''
                """,
                (banner_id,),
            ).fetchone()
            if not banner or (not banner["is_admin_created"] and not banner["paid_at"]):
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {"error": "El banner debe estar pagado y tener contenido para publicarse."},
                )
                return
            expires_at = (now + timedelta(days=banner["duration_days"])).isoformat(
                timespec="seconds"
            )
            connection.execute(
                """
                UPDATE superfeatured_banners
                SET status = 'active', starts_at = ?, expires_at = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND status = 'pending_review'
                """,
                (now_text, expires_at, banner_id),
            )
        self.send_json(
            HTTPStatus.OK,
            {"banner_id": banner_id, "status": "active", "expires_at": expires_at},
        )

    def handle_admin_featured_events(self):
        with connect_database() as connection:
            rows = connection.execute(
                """
                SELECT featured_events.id, featured_events.owner_id,
                       featured_events.business_id, featured_events.duration_days,
                       featured_events.amount_clp, featured_events.status,
                       featured_events.created_at, users.full_name AS client_name,
                       businesses.name AS business_name
                FROM featured_events
                JOIN users ON users.id = featured_events.owner_id
                JOIN businesses ON businesses.id = featured_events.business_id
                WHERE featured_events.status = 'pending'
                ORDER BY featured_events.created_at
                """
            ).fetchall()
        self.send_json(HTTPStatus.OK, {"events": [dict(row) for row in rows]})

    def handle_confirm_featured_event(self, path):
        event_id = unquote(path[len("/api/admin/featured-events/"):-len("/confirm")])
        if not event_id or "/" in event_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Solicitud de destacado no encontrada."})
            return
        payload = self.read_json()
        payment_method = payload.get("payment_method", "virtual")
        paid_at = payload.get("paid_at")
        if payment_method not in {"virtual", "cash"}:
            raise ValueError("Selecciona pago virtual o en efectivo.")
        if paid_at is None:
            paid_date = datetime.now(timezone.utc)
        else:
            if not isinstance(paid_at, str):
                raise ValueError("La fecha de pago no es válida.")
            try:
                paid_date = datetime.strptime(paid_at, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except ValueError as error:
                raise ValueError("La fecha de pago debe tener formato AAAA-MM-DD.") from error
            if paid_date.date() > datetime.now(timezone.utc).date():
                raise ValueError("La fecha de pago no puede estar en el futuro.")
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            event = connection.execute(
                """
                SELECT owner_id, business_id, duration_days, amount_clp
                FROM featured_events WHERE id = ? AND status = 'pending'
                """,
                (event_id,),
            ).fetchone()
            if not event:
                self.send_json(HTTPStatus.CONFLICT, {"error": "La solicitud ya fue procesada o no existe."})
                return
            expires_at = (paid_date + timedelta(days=event["duration_days"])).isoformat(timespec="seconds")
            paid_at_text = paid_date.isoformat(timespec="seconds")
            connection.execute(
                """
                UPDATE featured_events
                SET status = 'active', paid_at = ?, expires_at = ?
                WHERE id = ? AND status = 'pending'
                """,
                (paid_at_text, expires_at, event_id),
            )
            connection.execute(
                """
                INSERT INTO payments (
                  id, owner_id, business_id, featured_event_id, amount_clp,
                  status, payment_method, paid_at
                )
                VALUES (?, ?, ?, ?, ?, 'approved', ?, ?)
                """,
                (
                    str(uuid.uuid4()), event["owner_id"], event["business_id"],
                    event_id, event["amount_clp"], payment_method, paid_at_text,
                ),
            )
        self.send_json(
            HTTPStatus.OK,
            {"event_id": event_id, "status": "active", "expires_at": expires_at},
        )

    def handle_admin_event_flash(self):
        with connect_database() as connection:
            rows = connection.execute(
                """
                SELECT id, title, body, image_url, target_url, duration_days,
                       starts_at, expires_at, status
                FROM event_flash_posts
                ORDER BY created_at DESC
                """
            ).fetchall()
        self.send_json(HTTPStatus.OK, {"posts": [dict(row) for row in rows]})

    def handle_create_event_flash(self, user):
        payload = self.read_json()
        title = payload.get("title", "")
        body = payload.get("body", "")
        image_url = payload.get("image_url", "")
        target_url = payload.get("target_url", "")
        duration_days = payload.get("duration_days")
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 120:
            raise ValueError("El título debe tener entre 1 y 120 caracteres.")
        if not isinstance(body, str) or not body.strip() or len(body.strip()) > 2000:
            raise ValueError("El contenido debe tener entre 1 y 2000 caracteres.")
        if not isinstance(image_url, str) or len(image_url) > 500:
            raise ValueError("La imagen indicada no es válida.")
        if not isinstance(target_url, str) or len(target_url) > 1000:
            raise ValueError("El enlace indicado no es válido.")
        if target_url:
            parsed_url = urlsplit(target_url)
            if not (
                parsed_url.scheme in {"http", "https"} and parsed_url.netloc
                or target_url.startswith("/") and not target_url.startswith("//")
            ):
                raise ValueError("El enlace debe ser una URL segura HTTP/HTTPS o una ruta local.")
        if type(duration_days) is not int or duration_days not in FEATURED_EVENT_DURATIONS:
            raise ValueError("Selecciona un período de duración válido.")
        starts_at = datetime.now(timezone.utc)
        expires_at = starts_at + timedelta(days=duration_days)
        post_id = str(uuid.uuid4())
        with connect_database() as connection:
            connection.execute(
                """
                INSERT INTO event_flash_posts (
                  id, owner_id, title, body, image_url, target_url, duration_days,
                  starts_at, expires_at, created_by
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    post_id, user["id"], title.strip(), body.strip(), image_url.strip(),
                    target_url.strip(), duration_days,
                    starts_at.isoformat(timespec="seconds"),
                    expires_at.isoformat(timespec="seconds"),
                    user["id"],
                ),
            )
        self.send_json(HTTPStatus.CREATED, {"id": post_id, "expires_at": expires_at.isoformat(timespec="seconds")})

    def handle_delete_event_flash(self, path):
        post_id = unquote(path.removeprefix("/api/admin/event-flash/"))
        if not post_id or "/" in post_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "EventoFlash no encontrado."})
            return
        with connect_database() as connection:
            result = connection.execute(
                "UPDATE event_flash_posts SET status = 'archived', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (post_id,),
            )
        if result.rowcount == 0:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "EventoFlash no encontrado."})
            return
        self.send_json(HTTPStatus.OK, {"id": post_id, "archived": True})

    def save_story_upload(self, owner_id, media_type, extension, media_data, thumbnail_data):
        media_directory = ROOT / "uploads" / "stories"
        media_directory.mkdir(parents=True, exist_ok=True)
        media_id = uuid.uuid4().hex
        filename = "{}{}".format(media_id, extension)
        media_url = "/uploads/stories/{}".format(filename)
        media_path = media_directory / filename
        thumbnail_url = "/uploads/stories/{}.thumb.webp".format(media_id)
        thumbnail_path = media_directory / "{}.thumb.webp".format(media_id)
        try:
            media_path.write_bytes(media_data)
            thumbnail_path.write_bytes(thumbnail_data)
            with connect_database() as connection:
                connection.execute(
                    """
                    INSERT INTO story_uploads (id, owner_id, media_url, media_type, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        owner_id,
                        media_url,
                        media_type,
                        datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    ),
                )
        except (sqlite3.Error, OSError):
            if media_path.is_file():
                media_path.unlink()
            if thumbnail_path.is_file():
                thumbnail_path.unlink()
            raise
        self.send_json(
            HTTPStatus.CREATED,
            {"media_url": media_url, "thumbnail_url": thumbnail_url},
        )

    def handle_upload_story_image(self, user):
        extension, image_data = self.read_image_upload(allow_gif=True)
        image_dimensions(image_data, extension)
        extension, image_data, thumbnail_data = process_image_upload(extension, image_data)
        self.save_story_upload(
            user["id"], "image", extension, image_data, thumbnail_data
        )

    def handle_create_story(self, user):
        payload = self.read_json()
        business_id = payload.get("business_id")
        text_content = payload.get("text", "")
        image_url = payload.get("image_url", "")
        if not isinstance(business_id, str) or not business_id:
            raise ValueError("Selecciona el local al que pertenece la historia.")
        if not isinstance(text_content, str) or len(text_content.strip()) > 500:
            raise ValueError("El texto de la historia no puede superar 500 caracteres.")
        text_content = text_content.strip()
        if payload.get("audio_url") or payload.get("audio_name"):
            raise ValueError("Las historias no admiten música.")
        if not isinstance(image_url, str) or len(image_url) > 2048:
            raise ValueError("La dirección del archivo de imagen no es válida.")
        if image_url:
            story_media_path(image_url)
        if not text_content and not image_url:
            raise ValueError("Agrega texto o selecciona una imagen para tu historia.")

        cleanup_expired_stories()
        now = datetime.now(timezone.utc)
        now_text = now.isoformat(timespec="seconds")
        daily_cutoff = (now - STORY_LIFETIME).isoformat(timespec="seconds")
        story_id = str(uuid.uuid4())
        with _story_lock:
            with connect_database() as connection:
                business = connection.execute(
                    """
                    SELECT id, owner_id FROM businesses
                    WHERE id = ? AND status = 'active'
                    """,
                    (business_id,),
                ).fetchone()
                if not business:
                    raise ValueError("No puedes publicar historias para este local.")
                if "admin" not in user["roles"]:
                    if "publisher" not in user["roles"] or business["owner_id"] != user["id"]:
                        raise ValueError("Solo puedes publicar historias para tus propios locales.")
                    membership = get_client_membership(connection, user["id"])
                    if not membership or not membership["is_paid"]:
                        raise ValueError("Necesitas un plan vigente para publicar historias.")
                recent_story_count = connection.execute(
                    """
                    SELECT COUNT(*) FROM stories
                    WHERE business_id = ? AND created_at >= ? AND expires_at > ?
                    """,
                    (business_id, daily_cutoff, now_text),
                ).fetchone()[0]
                if recent_story_count >= STORY_DAILY_LIMIT:
                    raise ValueError("Este local ya alcanzó el máximo de 5 historias en las últimas 24 horas.")

                uploads = {}
                for media_type, media_url in (("image", image_url),):
                    if not media_url:
                        continue
                    upload = connection.execute(
                        """
                        SELECT id FROM story_uploads
                        WHERE owner_id = ? AND media_url = ? AND media_type = ?
                        """,
                        (user["id"], media_url, media_type),
                    ).fetchone()
                    if not upload:
                        raise ValueError("El archivo seleccionado no pertenece a tu cuenta o ya fue utilizado.")
                    uploads[media_type] = upload["id"]

                connection.execute(
                    """
                    INSERT INTO stories (
                      id, business_id, owner_id, story_type, text_content,
                      image_url, audio_url, audio_name, created_at, expires_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        story_id,
                        business_id,
                        business["owner_id"] or user["id"],
                        "image" if image_url else "text",
                        text_content,
                        image_url,
                        "",
                        "",
                        now_text,
                        (now + STORY_LIFETIME).isoformat(timespec="seconds"),
                    ),
                )
                if uploads:
                    connection.executemany(
                        "DELETE FROM story_uploads WHERE id = ?",
                        [(upload_id,) for upload_id in uploads.values()],
                    )

        self.send_json(
            HTTPStatus.CREATED,
            {
                "story": {
                    "id": story_id,
                    "business_id": business_id,
                    "story_type": "image" if image_url else "text",
                    "text": text_content,
                    "image_url": image_url,
                    "audio_url": "",
                    "audio_name": "",
                    "created_at": now_text,
                    "expires_at": (now + STORY_LIFETIME).isoformat(timespec="seconds"),
                },
                "stories_remaining_today": max(0, STORY_DAILY_LIMIT - recent_story_count - 1),
            },
        )

    def handle_delete_story(self, path, user):
        if path.startswith("/api/admin/stories/"):
            story_prefix = "/api/admin/stories/"
        elif path.startswith("/api/account/stories/"):
            story_prefix = "/api/account/stories/"
        else:
            story_prefix = "/api/stories/"
        story_id = unquote(path.removeprefix(story_prefix))
        if not story_id or "/" in story_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró la historia."})
            return
        with _story_lock:
            with connect_database() as connection:
                story = connection.execute(
                    """
                    SELECT id, owner_id, image_url, audio_url
                    FROM stories WHERE id = ?
                    """,
                    (story_id,),
                ).fetchone()
                if not story:
                    self.send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró la historia."})
                    return
                if "admin" not in user["roles"] and story["owner_id"] != user["id"]:
                    self.send_json(HTTPStatus.FORBIDDEN, {"error": "Solo Administración o el dueño del local pueden eliminar la historia."})
                    return
                media_urls = (story["image_url"], story["audio_url"])
                connection.execute("DELETE FROM stories WHERE id = ?", (story_id,))
        remove_story_media(media_urls)
        self.send_json(HTTPStatus.OK, {"deleted": True})

    def handle_login(self):
        payload = self.read_json()
        email = payload.get("email", "")
        password = payload.get("password", "")
        if not isinstance(email, str) or not isinstance(password, str):
            raise ValueError("Correo y contraseña son obligatorios.")
        normalized_email = email.strip().lower()
        if (
            len(normalized_email) > 254
            or not EMAIL_PATTERN.fullmatch(normalized_email)
            or not password
            or len(password) > 1024
        ):
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "Correo o contraseña incorrectos."})
            return

        now = datetime.now(timezone.utc)
        now_text = now.isoformat(timespec="seconds")
        cutoff = (now - LOGIN_ATTEMPT_WINDOW).isoformat(timespec="seconds")
        email_hash = hashlib.sha256(normalized_email.encode("utf-8")).hexdigest()
        ip_hash = hashlib.sha256(self.client_address[0].encode("utf-8")).hexdigest()
        rate_limited = False
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "DELETE FROM login_attempts WHERE attempted_at < ?",
                (cutoff,),
            )
            email_ip_attempts = connection.execute(
                """
                SELECT COUNT(*) FROM login_attempts
                WHERE email_hash = ? AND ip_hash = ? AND attempted_at >= ?
                """,
                (email_hash, ip_hash, cutoff),
            ).fetchone()[0]
            ip_attempts = connection.execute(
                """
                SELECT COUNT(*) FROM login_attempts
                WHERE ip_hash = ? AND attempted_at >= ?
                """,
                (ip_hash, cutoff),
            ).fetchone()[0]
            rate_limited = (
                email_ip_attempts >= LOGIN_MAX_ATTEMPTS_PER_EMAIL_IP
                or ip_attempts >= LOGIN_MAX_ATTEMPTS_PER_IP
            )
            if not rate_limited:
                connection.execute(
                    """
                    INSERT INTO login_attempts (email_hash, ip_hash, attempted_at)
                    VALUES (?, ?, ?)
                    """,
                    (email_hash, ip_hash, now_text),
                )
            user = connection.execute(
                """
                SELECT id, email, full_name, password_hash
                FROM users
                WHERE email = ? AND is_demo = 0 AND is_active = 1
                """,
                (normalized_email,),
            ).fetchone()
        if rate_limited:
            self.send_json(
                HTTPStatus.TOO_MANY_REQUESTS,
                {"error": "Demasiados intentos de inicio de sesión. Espera 15 minutos."},
                {"Retry-After": str(int(LOGIN_ATTEMPT_WINDOW.total_seconds()))},
            )
            return
        if not user or not user["password_hash"] or not verify_password(password, user["password_hash"]):
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "Correo o contraseña incorrectos."})
            return

        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
        expires_at = (datetime.now(timezone.utc) + SESSION_TTL).isoformat(timespec="seconds")
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "DELETE FROM login_attempts WHERE email_hash = ? AND ip_hash = ?",
                (email_hash, ip_hash),
            )
            connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (datetime.now(timezone.utc).isoformat(timespec="seconds"),))
            connection.execute(
                "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                (token_hash, user["id"], expires_at),
            )
            roles = connection.execute(
                "SELECT role FROM user_roles WHERE user_id = ? ORDER BY role",
                (user["id"],),
            ).fetchall()
        cookie = "{}={}; Path=/; HttpOnly; SameSite=Strict; Max-Age={}".format(
            SESSION_COOKIE,
            token,
            int(SESSION_TTL.total_seconds()),
        )
        if self.headers.get("X-Forwarded-Proto") == "https":
            cookie += "; Secure"
        self.send_json(
            HTTPStatus.OK,
            {
                "user": {
                    "id": user["id"],
                    "email": user["email"],
                    "full_name": user["full_name"],
                    "roles": [row["role"] for row in roles],
                }
            },
            {"Set-Cookie": cookie},
        )

    def google_redirect_location(self, settings, query):
        base_url = settings["public_url"] if settings else ""
        return "{}{}".format(base_url, "/?" + urlencode(query))

    def redirect_google_error(self, error, mode="", settings=None):
        query = {"google_error": error}
        if mode in {"login", "register"}:
            query["google_mode"] = mode
        secure = bool(settings and settings["is_secure"])
        self.send_redirect(
            self.google_redirect_location(settings, query),
            (
                self.make_cookie_header(
                    GOOGLE_OAUTH_STATE_COOKIE,
                    "",
                    0,
                    secure=secure,
                ),
            ),
        )

    def create_local_session(self, connection, user_id):
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        connection.execute(
            "DELETE FROM sessions WHERE expires_at <= ?",
            (now.isoformat(timespec="seconds"),),
        )
        connection.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (
                hashlib.sha256(token.encode("ascii")).hexdigest(),
                user_id,
                (now + SESSION_TTL).isoformat(timespec="seconds"),
            ),
        )
        return token

    def handle_google_oauth_start(self):
        payload = self.read_json()
        mode = payload.get("mode")
        if mode not in {"login", "register"}:
            raise ValueError("El tipo de autenticación con Google no es válido.")
        settings = google_oauth_settings()
        if not settings:
            self.send_json(
                HTTPStatus.SERVICE_UNAVAILABLE,
                {"error": "Google OAuth no está configurado en el servidor."},
            )
            return
        if mode == "register":
            draft = sanitize_google_registration_draft(payload.get("registration_draft", {}))
        else:
            draft = {}

        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        expires_at = (now + GOOGLE_OAUTH_TTL).isoformat(timespec="seconds")
        state_hash = hashlib.sha256(state.encode("ascii")).hexdigest()
        with connect_database() as connection:
            connection.execute(
                "DELETE FROM google_oauth_states WHERE expires_at <= ?",
                (now.isoformat(timespec="seconds"),),
            )
            connection.execute(
                "DELETE FROM google_registration_tokens WHERE expires_at <= ?",
                (now.isoformat(timespec="seconds"),),
            )
            connection.execute(
                """
                INSERT INTO google_oauth_states
                  (state_hash, nonce_hash, mode, registration_draft_json, expires_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    state_hash,
                    hashlib.sha256(nonce.encode("ascii")).hexdigest(),
                    mode,
                    json.dumps(draft, ensure_ascii=False),
                    expires_at,
                ),
            )
        authorization_url = "https://accounts.google.com/o/oauth2/v2/auth?{}".format(
            urlencode(
                {
                    "client_id": settings["client_id"],
                    "redirect_uri": settings["redirect_uri"],
                    "response_type": "code",
                    "scope": "openid email profile",
                    "state": state,
                    "nonce": nonce,
                }
            )
        )
        self.send_json(
            HTTPStatus.OK,
            {"authorization_url": authorization_url},
            {
                "Set-Cookie": self.make_cookie_header(
                    GOOGLE_OAUTH_STATE_COOKIE,
                    state,
                    GOOGLE_OAUTH_TTL.total_seconds(),
                    secure=settings["is_secure"],
                )
            },
        )

    def handle_google_oauth_callback(self):
        settings = google_oauth_settings()
        query = parse_qs(urlsplit(self.path).query)
        state = query.get("state", [""])[0]
        cookie_state = self.cookie_value(GOOGLE_OAUTH_STATE_COOKIE)
        if (
            not settings
            or not state
            or len(state) > 256
            or not cookie_state
            or not hmac.compare_digest(state, cookie_state)
        ):
            self.redirect_google_error("invalid_state", settings=settings)
            return

        state_hash = hashlib.sha256(state.encode("ascii")).hexdigest()
        now_text = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with connect_database() as connection:
            oauth_state = connection.execute(
                """
                SELECT nonce_hash, mode, registration_draft_json
                FROM google_oauth_states
                WHERE state_hash = ? AND expires_at > ?
                """,
                (state_hash, now_text),
            ).fetchone()
            if oauth_state:
                connection.execute(
                    "DELETE FROM google_oauth_states WHERE state_hash = ?",
                    (state_hash,),
                )
        if not oauth_state:
            self.redirect_google_error("invalid_state", settings=settings)
            return

        mode = oauth_state["mode"]
        provider_error = query.get("error", [""])[0]
        if provider_error:
            self.redirect_google_error(
                "cancelled" if provider_error == "access_denied" else "oauth_failed",
                mode,
                settings,
            )
            return
        code = query.get("code", [""])[0]
        if not code or len(code) > 4096:
            self.redirect_google_error("oauth_failed", mode, settings)
            return

        try:
            token = exchange_google_code(code, settings)
            claims = verify_google_id_token(token, settings["client_id"])
        except GoogleOAuthError:
            self.redirect_google_error("verification_failed", mode, settings)
            return

        nonce = claims.get("nonce", "")
        subject = claims.get("sub", "")
        email = claims.get("email", "")
        full_name = claims.get("name", "")
        if (
            not isinstance(nonce, str)
            or not hmac.compare_digest(
                hashlib.sha256(nonce.encode("utf-8")).hexdigest(),
                oauth_state["nonce_hash"],
            )
            or not isinstance(subject, str)
            or not subject
            or len(subject) > 255
            or not isinstance(email, str)
            or len(email.strip()) > 254
            or not EMAIL_PATTERN.fullmatch(email.strip())
            or claims.get("email_verified") is not True
            or not isinstance(full_name, str)
        ):
            self.redirect_google_error("verification_failed", mode, settings)
            return
        email = email.strip().lower()
        full_name = full_name.strip()[:120]

        registration_draft = sanitize_google_registration_draft(
            json.loads(oauth_state["registration_draft_json"])
        )
        now = datetime.now(timezone.utc)
        now_text = now.isoformat(timespec="seconds")
        session_token = None
        registration_token = None
        error = None
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            identity = connection.execute(
                """
                SELECT users.id, users.is_active, users.is_demo
                FROM google_identities
                JOIN users ON users.id = google_identities.user_id
                WHERE google_identities.google_sub = ?
                """,
                (subject,),
            ).fetchone()
            user = identity or connection.execute(
                """
                SELECT id, is_active, is_demo
                FROM users
                WHERE email = ?
                """,
                (email,),
            ).fetchone()
            if user and (not user["is_active"] or user["is_demo"]):
                error = "account_unavailable"
            elif user:
                linked_identity = connection.execute(
                    "SELECT google_sub FROM google_identities WHERE user_id = ?",
                    (user["id"],),
                ).fetchone()
                if linked_identity and linked_identity["google_sub"] != subject:
                    error = "account_linked"
                else:
                    if not linked_identity:
                        connection.execute(
                            "INSERT INTO google_identities (google_sub, user_id) VALUES (?, ?)",
                            (subject, user["id"]),
                        )
                    session_token = self.create_local_session(connection, user["id"])
            elif mode == "login":
                error = "not_registered"
            else:
                registration_token = secrets.token_urlsafe(32)
                connection.execute(
                    """
                    INSERT INTO google_registration_tokens
                      (token_hash, google_sub, email, full_name,
                       registration_draft_json, expires_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        hashlib.sha256(registration_token.encode("ascii")).hexdigest(),
                        subject,
                        email,
                        full_name,
                        json.dumps(registration_draft, ensure_ascii=False),
                        (now + GOOGLE_OAUTH_TTL).isoformat(timespec="seconds"),
                    ),
                )

        clear_state_cookie = self.make_cookie_header(
            GOOGLE_OAUTH_STATE_COOKIE,
            "",
            0,
            secure=settings["is_secure"],
        )
        if error:
            self.redirect_google_error(error, mode, settings)
            return
        if session_token:
            session_cookie = self.make_cookie_header(
                SESSION_COOKIE,
                session_token,
                SESSION_TTL.total_seconds(),
                secure=settings["is_secure"],
            )
            destination = self.google_redirect_location(
                settings,
                {"google_login": "existing" if mode == "register" else "1"},
            )
            self.send_redirect(destination, (clear_state_cookie, session_cookie))
            return

        registration_cookie = self.make_cookie_header(
            GOOGLE_REGISTRATION_COOKIE,
            registration_token,
            GOOGLE_OAUTH_TTL.total_seconds(),
            secure=settings["is_secure"],
        )
        self.send_redirect(
            self.google_redirect_location(settings, {"google_registration": "1"}),
            (clear_state_cookie, registration_cookie),
        )

    def handle_google_registration_profile(self):
        token = self.cookie_value(GOOGLE_REGISTRATION_COOKIE)
        if not token or len(token) > 256:
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "Vuelve a verificar tu cuenta con Google."})
            return
        token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
        with connect_database() as connection:
            registration = connection.execute(
                """
                SELECT email, full_name, registration_draft_json
                FROM google_registration_tokens
                WHERE token_hash = ? AND expires_at > ?
                """,
                (token_hash, datetime.now(timezone.utc).isoformat(timespec="seconds")),
            ).fetchone()
        if not registration:
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "Vuelve a verificar tu cuenta con Google."})
            return
        self.send_json(
            HTTPStatus.OK,
            {
                "email": registration["email"],
                "full_name": registration["full_name"],
                "registration_draft": json.loads(registration["registration_draft_json"]),
            },
        )

    def handle_google_registration(self):
        token = self.cookie_value(GOOGLE_REGISTRATION_COOKIE)
        if not token or len(token) > 256:
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "Vuelve a verificar tu cuenta con Google."})
            return
        token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
        now_text = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with connect_database() as connection:
            registration = connection.execute(
                """
                SELECT google_sub, email, full_name
                FROM google_registration_tokens
                WHERE token_hash = ? AND expires_at > ?
                """,
                (token_hash, now_text),
            ).fetchone()
        if not registration:
            self.send_json(
                HTTPStatus.UNAUTHORIZED,
                {"error": "La verificación de Google expiró. Intenta nuevamente."},
                {
                    "Set-Cookie": self.make_cookie_header(
                        GOOGLE_REGISTRATION_COOKIE,
                        "",
                        0,
                    )
                },
            )
            return
        self.handle_register(
            google_identity=registration,
            google_registration_token_hash=token_hash,
        )

    def handle_register(self, google_identity=None, google_registration_token_hash=None):
        payload = self.read_json()
        full_name = payload.get("full_name", "")
        email = payload.get("email", "")
        phone = payload.get("phone", "")
        address = payload.get("address", "")
        password = payload.get("password", "")
        plan_id = payload.get("plan_id", "")
        featured_slots = payload.get("featured_slots", 0)
        banner_days = payload.get("superfeatured_banner_days", 0)
        banner_title = payload.get("superfeatured_banner_title", "")
        banner_brief = payload.get("superfeatured_banner_brief", "")
        banner_target_url = payload.get("superfeatured_banner_target_url", "")
        banner_content_mode = payload.get("superfeatured_banner_content_mode", "admin")
        if not isinstance(full_name, str) or not full_name.strip() or len(full_name.strip()) > 120:
            raise ValueError("Ingresa tu nombre completo (máximo 120 caracteres).")
        if not isinstance(email, str):
            raise ValueError("Ingresa un correo electrónico válido.")
        normalized_email = email.strip().lower()
        if len(normalized_email) > 254 or not EMAIL_PATTERN.fullmatch(normalized_email):
            raise ValueError("Ingresa un correo electrónico válido.")
        if not isinstance(phone, str) or len(phone.strip()) > 40:
            raise ValueError("El teléfono no puede superar 40 caracteres.")
        if not isinstance(address, str) or len(address.strip()) > 255:
            raise ValueError("La dirección no puede superar 255 caracteres.")
        phone = phone.strip()
        phone_digits = re.sub(r"\D", "", phone)
        if phone and not 7 <= len(phone_digits) <= 15:
            raise ValueError("Ingresa un teléfono válido con código de país.")
        if google_identity:
            if normalized_email != google_identity["email"]:
                raise ValueError("Usa el correo verificado de tu cuenta de Google.")
            password_hash = None
        else:
            if not is_valid_new_password(password):
                raise ValueError("La contraseña debe tener entre 12 y 128 caracteres.")
            password_hash = encode_password(password)
        if not isinstance(plan_id, str):
            raise ValueError("El plan seleccionado no es válido.")
        if type(banner_days) is not int or not 0 <= banner_days <= SUPERFEATURED_MAX_DURATION_DAYS:
            raise ValueError("La cantidad de días del banner no es válida.")
        if banner_days and (
            not isinstance(banner_title, str)
            or not banner_title.strip()
            or len(banner_title.strip()) > 120
        ):
            raise ValueError("Indica qué quieres promocionar (máximo 120 caracteres).")
        if banner_days and banner_content_mode not in {"admin", "customer"}:
            raise ValueError("Selecciona quién preparará el banner.")
        if banner_days and (
            not isinstance(banner_brief, str)
            or len(banner_brief.strip()) > 1000
            or (banner_content_mode == "admin" and not banner_brief.strip())
        ):
            raise ValueError("Describe el contenido del banner en hasta 1000 caracteres.")
        if not isinstance(banner_brief, str) or len(banner_brief) > 1000:
            raise ValueError("La descripción del banner no puede superar 1000 caracteres.")
        if banner_days:
            banner_target_url = validate_motion_target_url(banner_target_url)

        user_id = str(uuid.uuid4())
        session_token = None
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if google_identity:
                pending_registration = connection.execute(
                    """
                    SELECT google_sub, email
                    FROM google_registration_tokens
                    WHERE token_hash = ? AND expires_at > ?
                    """,
                    (
                        google_registration_token_hash,
                        datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    ),
                ).fetchone()
                if (
                    not pending_registration
                    or pending_registration["google_sub"] != google_identity["google_sub"]
                    or pending_registration["email"] != normalized_email
                ):
                    self.send_json(
                        HTTPStatus.UNAUTHORIZED,
                        {"error": "La verificación de Google expiró. Intenta nuevamente."},
                    )
                    return
            site_mode = get_site_mode(connection)
            if site_mode == "free":
                if plan_id or featured_slots not in (0, None) or banner_days:
                    raise ValueError(
                        "El sitio está en modo gratuito. Actualiza el formulario para registrarte sin cobros."
                    )
                plan = None
                featured_slots = 0
                plan_amount = 0
                featured_unit_price = 0
                banner_amount = 0
            else:
                if not plan_id:
                    raise ValueError("Selecciona un plan mensual.")
                plan = connection.execute(
                    "SELECT id, max_businesses FROM plans WHERE id = ? AND is_active = 1",
                    (plan_id,),
                ).fetchone()
                if not plan:
                    raise ValueError("El plan seleccionado no está disponible.")
                featured_slots = validate_featured_slots(
                    featured_slots,
                    plan["max_businesses"],
                )
                plan_amount = get_pricing_amount(connection, "plan", 30, plan_id)
                featured_unit_price = get_pricing_amount(
                    connection, "featured_monthly", 30
                )
                banner_daily_rate = get_pricing_amount(
                    connection, "superfeatured_banner_day", 1
                )
                banner_amount = banner_days * banner_daily_rate
                if banner_days and (
                    banner_daily_rate <= 0 or banner_amount > 100000000
                ):
                    raise ValueError("El banner superdestacado no está disponible para ese período.")
            if connection.execute(
                "SELECT 1 FROM users WHERE email = ?",
                (normalized_email,),
            ).fetchone():
                self.send_json(HTTPStatus.CONFLICT, {"error": "Ya existe una cuenta con ese correo."})
                return
            connection.execute(
                """
                INSERT INTO users (id, email, full_name, phone, address, password_hash)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, normalized_email, full_name.strip(), phone, address.strip(), password_hash),
            )
            connection.execute(
                "INSERT INTO user_roles (user_id, role) VALUES (?, 'publisher')",
                (user_id,),
            )
            if google_identity:
                connection.execute(
                    "INSERT INTO google_identities (google_sub, user_id) VALUES (?, ?)",
                    (google_identity["google_sub"], user_id),
                )
            if site_mode == "paid":
                connection.execute(
                    """
                    INSERT INTO client_plan_assignments (
                      id, client_id, plan_id, payment_method, featured_slots,
                      quoted_plan_amount_clp, quoted_featured_unit_price_clp
                    )
                    VALUES (?, ?, ?, 'virtual', ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        user_id,
                        plan_id,
                        featured_slots,
                        plan_amount,
                        featured_unit_price,
                    ),
                )
            banner_id = ""
            if banner_days:
                banner_id = str(uuid.uuid4())
                connection.execute(
                    """
                    INSERT INTO superfeatured_banners (
                      id, owner_id, title, brief, target_url, duration_days,
                      daily_rate_clp, amount_clp, content_mode, status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending_payment')
                    """,
                    (
                        banner_id,
                        user_id,
                        banner_title.strip(),
                        banner_brief.strip(),
                        banner_target_url,
                        banner_days,
                        banner_daily_rate,
                        banner_amount,
                        banner_content_mode,
                    ),
                )
            if google_identity:
                session_token = self.create_local_session(connection, user_id)
                connection.execute(
                    "DELETE FROM google_registration_tokens WHERE token_hash = ?",
                    (google_registration_token_hash,),
                )
        headers = None
        if session_token:
            settings = google_oauth_settings()
            secure = bool(
                self.headers.get("X-Forwarded-Proto") == "https"
                or (settings and settings["is_secure"])
            )
            headers = {
                "Set-Cookie": [
                    self.make_cookie_header(
                        SESSION_COOKIE,
                        session_token,
                        SESSION_TTL.total_seconds(),
                        same_site="Strict",
                        secure=secure,
                    ),
                    self.make_cookie_header(
                        GOOGLE_REGISTRATION_COOKIE,
                        "",
                        0,
                        secure=secure,
                    ),
                ]
            }
        self.send_json(
            HTTPStatus.CREATED,
            {
                "ok": True,
                "plan_id": plan_id,
                "featured_slots": featured_slots,
                "superfeatured_banner_id": banner_id,
                "superfeatured_banner_amount_clp": banner_amount if banner_days else 0,
                "site_mode": site_mode,
            },
            headers,
        )

    def handle_password_reset_request(self):
        payload = self.read_json()
        email = payload.get("email", "")
        if not isinstance(email, str):
            raise ValueError("Ingresa un correo electrónico válido.")
        normalized_email = email.strip().lower()
        if len(normalized_email) > 254 or not EMAIL_PATTERN.fullmatch(normalized_email):
            raise ValueError("Ingresa un correo electrónico válido.")

        settings = password_reset_email_settings()
        if not settings:
            self.send_json(
                HTTPStatus.SERVICE_UNAVAILABLE,
                {"error": "La recuperación por correo aún no está configurada."},
            )
            return

        now = datetime.now(timezone.utc)
        now_text = now.isoformat(timespec="seconds")
        cutoff = (now - timedelta(hours=1)).isoformat(timespec="seconds")
        email_hash = hashlib.sha256(normalized_email.encode("utf-8")).hexdigest()
        ip_hash = hashlib.sha256(self.client_address[0].encode("utf-8")).hexdigest()
        reset_recipient = None
        reset_token = None
        with connect_database() as connection:
            connection.execute("DELETE FROM password_reset_tokens WHERE expires_at <= ?", (now_text,))
            connection.execute("DELETE FROM password_reset_requests WHERE requested_at < ?", (cutoff,))
            email_requests = connection.execute(
                """
                SELECT COUNT(*) FROM password_reset_requests
                WHERE email_hash = ? AND requested_at >= ?
                """,
                (email_hash, cutoff),
            ).fetchone()[0]
            ip_requests = connection.execute(
                """
                SELECT COUNT(*) FROM password_reset_requests
                WHERE ip_hash = ? AND requested_at >= ?
                """,
                (ip_hash, cutoff),
            ).fetchone()[0]
            if email_requests < 3 and ip_requests < 10:
                connection.execute(
                    """
                    INSERT INTO password_reset_requests (email_hash, ip_hash, requested_at)
                    VALUES (?, ?, ?)
                    """,
                    (email_hash, ip_hash, now_text),
                )
                user = connection.execute(
                    """
                    SELECT id, email FROM users
                    WHERE email = ? AND is_active = 1 AND is_demo = 0
                    """,
                    (normalized_email,),
                ).fetchone()
                if user:
                    reset_token = secrets.token_urlsafe(32)
                    token_hash = hashlib.sha256(reset_token.encode("ascii")).hexdigest()
                    expires_at = (now + PASSWORD_RESET_TTL).isoformat(timespec="seconds")
                    connection.execute(
                        "DELETE FROM password_reset_tokens WHERE user_id = ?",
                        (user["id"],),
                    )
                    connection.execute(
                        """
                        INSERT INTO password_reset_tokens
                          (token_hash, user_id, expires_at, created_at)
                        VALUES (?, ?, ?, ?)
                        """,
                        (token_hash, user["id"], expires_at, now_text),
                    )
                    reset_recipient = user["email"]

        if reset_recipient and reset_token:
            reset_url = "{}/#{}".format(
                settings["public_url"],
                urlencode({"reset_token": reset_token}),
            )
            try:
                send_password_reset_email(reset_recipient, reset_url, settings)
            except (OSError, smtplib.SMTPException) as error:
                sys.stderr.write(
                    "No se pudo enviar correo de recuperación (%s).\n"
                    % error.__class__.__name__
                )
                token_hash = hashlib.sha256(reset_token.encode("ascii")).hexdigest()
                with connect_database() as connection:
                    connection.execute(
                        "DELETE FROM password_reset_tokens WHERE token_hash = ?",
                        (token_hash,),
                    )
                self.send_json(
                    HTTPStatus.SERVICE_UNAVAILABLE,
                    {"error": "No se pudo enviar el correo de recuperación. Intenta nuevamente más tarde."},
                )
                return
        self.send_json(
            HTTPStatus.ACCEPTED,
            {
                "message": (
                    "Si el correo corresponde a una cuenta activa, recibirás "
                    "un enlace para restablecer la contraseña."
                )
            },
        )

    def handle_password_reset_confirmation(self):
        payload = self.read_json()
        token = payload.get("token", "")
        password = payload.get("password", "")
        if not isinstance(token, str) or not token or len(token) > 256:
            self.send_json(
                HTTPStatus.BAD_REQUEST,
                {"error": "El enlace no es válido, expiró o ya fue utilizado."},
            )
            return
        if not is_valid_new_password(password):
            raise ValueError("La contraseña debe tener entre 12 y 128 caracteres.")

        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        now_text = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with connect_database() as connection:
            reset = connection.execute(
                """
                SELECT password_reset_tokens.user_id
                FROM password_reset_tokens
                JOIN users ON users.id = password_reset_tokens.user_id
                WHERE password_reset_tokens.token_hash = ?
                  AND password_reset_tokens.expires_at > ?
                  AND users.is_active = 1
                """,
                (token_hash, now_text),
            ).fetchone()
        if not reset:
            self.send_json(
                HTTPStatus.BAD_REQUEST,
                {"error": "El enlace no es válido, expiró o ya fue utilizado."},
            )
            return

        password_hash = encode_password(password)
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            reset = connection.execute(
                """
                SELECT password_reset_tokens.user_id
                FROM password_reset_tokens
                JOIN users ON users.id = password_reset_tokens.user_id
                WHERE password_reset_tokens.token_hash = ?
                  AND password_reset_tokens.expires_at > ?
                  AND users.is_active = 1
                """,
                (token_hash, datetime.now(timezone.utc).isoformat(timespec="seconds")),
            ).fetchone()
            if not reset:
                self.send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": "El enlace no es válido, expiró o ya fue utilizado."},
                )
                return
            user_id = reset["user_id"]
            connection.execute(
                """
                UPDATE users
                SET password_hash = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND is_active = 1
                """,
                (password_hash, user_id),
            )
            connection.execute(
                "DELETE FROM password_reset_tokens WHERE user_id = ?",
                (user_id,),
            )
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        self.send_json(
            HTTPStatus.OK,
            {"message": "Contraseña actualizada. Ya puedes iniciar sesión."},
        )

    def handle_logout(self):
        token = self.cookie_token()
        if token:
            token_hash = hashlib.sha256(token.encode("ascii")).hexdigest()
            with connect_database() as connection:
                connection.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
        self.send_json(
            HTTPStatus.OK,
            {"ok": True},
            {"Set-Cookie": "{}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0".format(SESSION_COOKIE)},
        )

    def handle_admin_summary(self):
        if not self.require_admin():
            return
        with connect_database() as connection:
            summary = {
                "users": connection.execute(
                    """
                    SELECT COUNT(*) FROM user_roles
                    JOIN users ON users.id = user_roles.user_id
                    WHERE user_roles.role = 'publisher' AND users.is_active = 1
                    """
                ).fetchone()[0],
                "businesses": connection.execute(
                    "SELECT COUNT(*) FROM businesses WHERE status != 'archived'"
                ).fetchone()[0],
                "payments": connection.execute("SELECT COUNT(*) FROM payments").fetchone()[0],
                "categories": connection.execute("SELECT COUNT(*) FROM categories WHERE is_active = 1").fetchone()[0],
            }
        self.send_json(HTTPStatus.OK, summary)

    def handle_admin_publications(self):
        if not self.require_admin():
            return
        with connect_database() as connection:
            site_mode = get_site_mode(connection)
            if site_mode == "paid":
                synchronize_membership_publications(connection)
            now_text = datetime.now(timezone.utc).isoformat(timespec="seconds")
            rows = connection.execute(
                """
                SELECT businesses.id, businesses.owner_id, businesses.category_id,
                       businesses.name, businesses.status,
                       businesses.suspension_reason,
                       businesses.featured_by_owner, businesses.featured_by_admin,
                       businesses.created_at, businesses.updated_at,
                       businesses.description, businesses.address,
                       businesses.phone, businesses.email,
                       businesses.latitude, businesses.longitude,
                       businesses.whatsapp_phone, businesses.logo_url,
                       businesses.cover_image_url,
                       businesses.gallery_urls_json, businesses.social_links_json,
                       categories.name AS category_name,
                       users.full_name AS owner_name, users.email AS owner_email,
                       EXISTS (
                         SELECT 1 FROM user_roles admin_roles
                         WHERE admin_roles.user_id = users.id
                           AND admin_roles.role = 'admin'
                       ) AS owner_is_admin
                FROM businesses
                JOIN categories ON categories.id = businesses.category_id
                LEFT JOIN users ON users.id = businesses.owner_id
                ORDER BY
                  CASE businesses.status
                    WHEN 'pending_review' THEN 0
                    WHEN 'draft' THEN 1
                    WHEN 'active' THEN 2
                    ELSE 3
                  END,
                  businesses.updated_at DESC
                """
            ).fetchall()
            featured_rows = connection.execute(
                """
                SELECT items.business_id, requests.status, requests.expires_at
                FROM featured_publication_request_items items
                JOIN featured_publication_requests requests
                  ON requests.id = items.request_id
                WHERE requests.status = 'pending'
                   OR (requests.status = 'active' AND requests.expires_at > ?)
                ORDER BY CASE requests.status WHEN 'active' THEN 0 ELSE 1 END,
                         requests.created_at DESC
                """,
                (now_text,),
            ).fetchall()
            paid_featured = {}
            for featured_row in featured_rows:
                paid_featured.setdefault(featured_row["business_id"], featured_row)
            publications = []
            for row in rows:
                paid_featured_publication = paid_featured.get(row["id"])
                publications.append(
                    {
                        "id": row["id"],
                        "owner_id": row["owner_id"],
                        "category_id": row["category_id"],
                        "name": row["name"],
                        "status": row["status"],
                        "suspension_reason": row["suspension_reason"],
                        "featured_by_owner": bool(row["featured_by_owner"]),
                        "featured_by_admin": bool(row["featured_by_admin"]),
                        "created_at": row["created_at"],
                        "updated_at": row["updated_at"],
                        "paid_featured_status": (
                            paid_featured_publication["status"]
                            if paid_featured_publication else ""
                        ),
                        "paid_featured_expires_at": (
                            paid_featured_publication["expires_at"]
                            if paid_featured_publication else ""
                        ),
                        "description": row["description"],
                        "address": row["address"],
                        "phone": row["phone"],
                        "email": row["email"],
                        "whatsapp_phone": row["whatsapp_phone"],
                        "logo_url": row["logo_url"],
                        "logoImage": row["logo_url"],
                        "cover_image_url": row["cover_image_url"],
                        "photos": json.loads(row["gallery_urls_json"] or "[]"),
                        "socials": json.loads(row["social_links_json"] or "{}"),
                        "owner_is_paid": bool(
                            site_mode == "free"
                            or row["owner_id"] is None
                            or row["owner_is_admin"]
                            or has_paid_plan(connection, row["owner_id"])
                        ),
                        "owner_is_admin": bool(row["owner_is_admin"]),
                        "latitude": row["latitude"],
                        "longitude": row["longitude"],
                        "category": row["category_name"],
                        "owner_name": row["owner_name"] or "",
                        "owner_email": row["owner_email"] or "",
                    }
                )
        self.send_json(
            HTTPStatus.OK,
            {"publications": publications},
        )

    def handle_admin_clients(self):
        if not self.require_admin():
            return
        with connect_database() as connection:
            rows = connection.execute(
                """
                SELECT users.id, users.full_name, users.email, users.phone, users.address, users.created_at,
                       (SELECT COUNT(*) FROM businesses
                        WHERE businesses.owner_id = users.id AND businesses.status != 'archived') AS business_count,
                       client_plan_assignments.plan_id, plans.name AS plan_name,
                       client_plan_assignments.quoted_plan_amount_clp AS amount_clp,
                       client_plan_assignments.quoted_featured_unit_price_clp
                         AS featured_unit_price_clp,
                       plans.max_businesses,
                       client_plan_assignments.payment_method,
                       client_plan_assignments.featured_slots,
                       EXISTS (
                         SELECT 1 FROM user_roles admin_roles
                         WHERE admin_roles.user_id = users.id
                           AND admin_roles.role = 'admin'
                       ) AS is_admin,
                       requests.plan_id AS requested_plan_id,
                       requested_plans.name AS requested_plan_name,
                       requests.quoted_plan_amount_clp AS requested_amount_clp,
                       requests.quoted_featured_unit_price_clp AS requested_featured_unit_price_clp,
                       requests.featured_slots AS requested_featured_slots,
                       0 AS is_paid
                FROM users
                JOIN user_roles ON user_roles.user_id = users.id
                LEFT JOIN client_plan_assignments ON client_plan_assignments.client_id = users.id
                LEFT JOIN plans ON plans.id = client_plan_assignments.plan_id
                LEFT JOIN client_plan_requests requests ON requests.client_id = users.id
                LEFT JOIN plans requested_plans ON requested_plans.id = requests.plan_id
                WHERE user_roles.role = 'publisher' AND users.is_demo = 0 AND users.is_active = 1
                ORDER BY users.created_at DESC, users.full_name COLLATE NOCASE
                """
            ).fetchall()
            plans = connection.execute(
                """
                SELECT plans.id, plans.name, pricing_options.amount_clp,
                       plans.max_businesses, plans.billing_period
                FROM plans
                JOIN pricing_options ON pricing_options.plan_id = plans.id
                  AND pricing_options.price_type = 'plan'
                  AND pricing_options.duration_days = 30
                  AND pricing_options.is_active = 1
                WHERE plans.is_active = 1
                ORDER BY pricing_options.amount_clp, plans.name COLLATE NOCASE
                """
            ).fetchall()
            clients = []
            for row in rows:
                membership = get_client_membership(connection, row["id"])
                clients.append(
                    {
                        "id": row["id"],
                        "is_admin": bool(row["is_admin"]),
                        "full_name": "Administrador" if row["is_admin"] else row["full_name"],
                        "email": row["email"],
                        "phone": row["phone"] or "",
                        "address": row["address"] or "",
                        "created_at": row["created_at"],
                        "business_count": row["business_count"],
                        "plan_id": row["plan_id"],
                        "plan_name": row["plan_name"] or "",
                        "amount_clp": row["amount_clp"],
                        "featured_unit_price_clp": row["featured_unit_price_clp"] or 0,
                        "max_businesses": row["max_businesses"] or 0,
                        "payment_method": row["payment_method"] or "",
                        "featured_slots": row["featured_slots"] or 0,
                        "pending_plan_request": (
                            {
                                "plan_id": row["requested_plan_id"],
                                "plan_name": row["requested_plan_name"],
                                "amount_clp": row["requested_amount_clp"],
                                "featured_slots": row["requested_featured_slots"],
                                "total_amount_clp": (
                                    row["requested_amount_clp"]
                                    + row["requested_featured_slots"]
                                    * row["requested_featured_unit_price_clp"]
                                ),
                            }
                            if row["requested_plan_id"] else None
                        ),
                        "is_paid": bool(membership and membership["is_paid"]),
                        "paid_at": membership["paid_at"] if membership else "",
                        "expires_on": membership["expires_on"] if membership else "",
                        "days_remaining": membership["days_remaining"] if membership else None,
                    }
                )
        self.send_json(
            HTTPStatus.OK,
            {
                "clients": clients,
                "plans": [
                    {
                        "id": row["id"],
                        "name": row["name"],
                        "amount_clp": row["amount_clp"],
                        "max_businesses": row["max_businesses"],
                        "billing_period": row["billing_period"],
                    }
                    for row in plans
                ],
            },
        )

    def handle_update_client(self, path):
        client_id = unquote(path.removeprefix("/api/admin/clients/"))
        if not client_id or "/" in client_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Cliente no encontrado."})
            return
        payload = self.read_json()
        full_name = payload.get("full_name", "")
        email = payload.get("email", "")
        phone = payload.get("phone", "")
        address = payload.get("address", "")
        plan_id = payload.get("plan_id", "")
        payment_method = payload.get("payment_method", "")
        normalized_email = email.strip().lower() if isinstance(email, str) else ""
        if not isinstance(full_name, str) or not full_name.strip() or len(full_name.strip()) > 120:
            raise ValueError("El nombre es obligatorio y no puede superar 120 caracteres.")
        if len(normalized_email) > 254 or not EMAIL_PATTERN.fullmatch(normalized_email):
            raise ValueError("Ingresa un correo electrónico válido.")
        if not isinstance(phone, str) or len(phone.strip()) > 40:
            raise ValueError("El teléfono no puede superar 40 caracteres.")
        if not isinstance(address, str) or len(address.strip()) > 255:
            raise ValueError("La dirección no puede superar 255 caracteres.")
        if not isinstance(plan_id, str) or not plan_id:
            raise ValueError("Selecciona un plan de pago.")
        if payment_method not in {"virtual", "cash"}:
            raise ValueError("Selecciona un medio de pago válido.")

        with connect_database() as connection:
            client = connection.execute(
                """
                SELECT users.id,
                       EXISTS (
                         SELECT 1 FROM user_roles admin_roles
                         WHERE admin_roles.user_id = users.id AND admin_roles.role = 'admin'
                       ) AS is_admin
                FROM users
                JOIN user_roles ON user_roles.user_id = users.id
                WHERE users.id = ? AND users.is_active = 1 AND user_roles.role = 'publisher'
                """,
                (client_id,),
            ).fetchone()
            if not client:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Cliente no encontrado."})
                return
            if client["is_admin"]:
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {"error": "La cuenta Administrador es propietaria del sistema y no se puede editar desde Clientes."},
                )
                return
            duplicate = connection.execute(
                "SELECT 1 FROM users WHERE email = ? AND id != ?",
                (normalized_email, client_id),
            ).fetchone()
            if duplicate:
                raise ValueError("Ya existe una cuenta con ese correo electrónico.")
            plan = connection.execute(
                "SELECT id, max_businesses FROM plans WHERE id = ? AND is_active = 1",
                (plan_id,),
            ).fetchone()
            if not plan:
                raise ValueError("El plan seleccionado no está disponible.")
            business_count = connection.execute(
                "SELECT COUNT(*) FROM businesses WHERE owner_id = ? AND status != 'archived'",
                (client_id,),
            ).fetchone()[0]
            if business_count > plan["max_businesses"]:
                raise ValueError(
                    "El cliente ya tiene más publicaciones que el cupo de este plan."
                )
            plan_amount = get_pricing_amount(connection, "plan", 30, plan_id)
            featured_unit_price = get_pricing_amount(
                connection, "featured_monthly", 30
            )
            connection.execute(
                """
                UPDATE users
                SET full_name = ?, email = ?, phone = ?, address = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (full_name.strip(), normalized_email, phone.strip(), address.strip(), client_id),
            )
            connection.execute(
                """
                INSERT INTO client_plan_assignments (
                  id, client_id, plan_id, payment_method,
                  quoted_plan_amount_clp, quoted_featured_unit_price_clp
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(client_id) DO UPDATE SET
                  plan_id = excluded.plan_id,
                  payment_method = excluded.payment_method,
                  quoted_plan_amount_clp = excluded.quoted_plan_amount_clp,
                  quoted_featured_unit_price_clp = excluded.quoted_featured_unit_price_clp,
                  created_at = CASE
                    WHEN client_plan_assignments.plan_id != excluded.plan_id
                    THEN CURRENT_TIMESTAMP
                    ELSE client_plan_assignments.created_at
                  END
                """,
                (
                    str(uuid.uuid4()), client_id, plan_id, payment_method,
                    plan_amount, featured_unit_price,
                ),
            )
        self.send_json(
            HTTPStatus.OK,
            {
                "client": {
                    "id": client_id,
                    "full_name": full_name.strip(),
                    "email": normalized_email,
                    "phone": phone.strip(),
                    "address": address.strip(),
                }
            },
        )

    def handle_delete_client(self, path):
        client_id = unquote(path.removeprefix("/api/admin/clients/"))
        if not client_id or "/" in client_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Cliente no encontrado."})
            return
        with connect_database() as connection:
            client = connection.execute(
                """
                SELECT users.id,
                       EXISTS (
                         SELECT 1 FROM user_roles admin_roles
                         WHERE admin_roles.user_id = users.id AND admin_roles.role = 'admin'
                       ) AS is_admin
                FROM users
                JOIN user_roles ON user_roles.user_id = users.id
                WHERE users.id = ? AND users.is_active = 1 AND user_roles.role = 'publisher'
                """,
                (client_id,),
            ).fetchone()
            if not client:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Cliente no encontrado."})
                return
            if client["is_admin"]:
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {"error": "La cuenta Administrador es propietaria del sistema y no se puede desactivar."},
                )
                return
            connection.execute(
                "UPDATE users SET is_active = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (client_id,),
            )
            connection.execute(
                """
                UPDATE businesses
                SET status = 'archived', updated_at = CURRENT_TIMESTAMP
                WHERE owner_id = ?
                """,
                (client_id,),
            )
        self.send_json(HTTPStatus.OK, {"id": client_id, "active": False})

    def handle_admin_payments(self):
        if not self.require_admin():
            return
        with connect_database() as connection:
            rows = connection.execute(
                """
                SELECT payments.id, payments.amount_clp, payments.currency, payments.status,
                       payments.created_at, payments.paid_at, payments.payment_method,
                       payments.featured_slots,
                       users.full_name AS client_name,
                       users.email AS client_email,
                       COALESCE(
                         businesses.name,
                         (
                           SELECT GROUP_CONCAT(selected_businesses.name, ', ')
                           FROM featured_publication_request_items items
                           JOIN businesses selected_businesses
                             ON selected_businesses.id = items.business_id
                           WHERE items.request_id = payments.featured_publication_request_id
                         ),
                         superfeatured_banners.title
                       ) AS business_name,
                       COALESCE(
                         plans.name,
                         CASE WHEN payments.featured_publication_request_id IS NOT NULL
                           THEN 'Destacado mensual'
                           WHEN payments.superfeatured_banner_id IS NOT NULL
                           THEN 'Banner superdestacado' END
                       ) AS plan_name
                FROM payments
                JOIN users ON users.id = payments.owner_id
                LEFT JOIN businesses ON businesses.id = payments.business_id
                LEFT JOIN plans ON plans.id = payments.plan_id
                LEFT JOIN superfeatured_banners
                  ON superfeatured_banners.id = payments.superfeatured_banner_id
                ORDER BY payments.created_at DESC
                """
            ).fetchall()
        self.send_json(
            HTTPStatus.OK,
            {
                "payments": [
                    {
                        "id": row["id"],
                        "amount_clp": row["amount_clp"],
                        "currency": row["currency"],
                        "status": row["status"],
                        "created_at": row["created_at"],
                        "paid_at": row["paid_at"],
                        "payment_method": row["payment_method"],
                        "featured_slots": row["featured_slots"],
                        "client_name": row["client_name"],
                        "client_email": row["client_email"],
                        "business_name": row["business_name"] or "",
                        "plan_name": row["plan_name"] or "",
                    }
                    for row in rows
                ]
            },
        )

    def handle_create_client(self):
        payload = self.read_json()
        full_name = payload.get("full_name", "")
        email = payload.get("email", "")
        phone = payload.get("phone", "")
        address = payload.get("address", "")
        password = payload.get("password", "")
        plan_id = payload.get("plan_id", "")
        featured_slots = payload.get("featured_slots", 0)
        payment_method = payload.get("payment_method", "")
        if not isinstance(full_name, str) or not full_name.strip() or len(full_name.strip()) > 120:
            raise ValueError("El nombre es obligatorio y no puede superar 120 caracteres.")
        if not isinstance(email, str) or len(email.strip()) > 254 or not EMAIL_PATTERN.fullmatch(email.strip()):
            raise ValueError("Ingresa un correo electr?nico v?lido.")
        if not isinstance(phone, str) or len(phone.strip()) > 40:
            raise ValueError("El tel?fono no puede superar 40 caracteres.")
        if not isinstance(address, str) or len(address.strip()) > 255:
            raise ValueError("La dirección no puede superar 255 caracteres.")
        if not is_valid_new_password(password):
            raise ValueError("La contraseña inicial debe tener entre 12 y 128 caracteres.")
        if not isinstance(plan_id, str):
            raise ValueError("El plan seleccionado no es válido.")

        normalized_email = email.strip().lower()
        client = {
            "id": str(uuid.uuid4()),
            "full_name": full_name.strip(),
            "email": normalized_email,
            "phone": phone.strip(),
            "address": address.strip(),
        }
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            site_mode = get_site_mode(connection)
            if site_mode == "free":
                if plan_id or featured_slots not in (0, None) or payment_method:
                    raise ValueError("En el modo gratuito no se asignan planes ni cobros.")
                featured_slots = 0
                plan_amount = 0
                featured_unit_price = 0
            else:
                if not plan_id:
                    raise ValueError("Selecciona un plan de pago.")
                if payment_method not in {"virtual", "cash"}:
                    raise ValueError("Selecciona pago virtual o en efectivo.")
                plan = connection.execute(
                    "SELECT id, max_businesses FROM plans WHERE id = ? AND is_active = 1",
                    (plan_id,),
                ).fetchone()
                if not plan:
                    raise ValueError("El plan seleccionado no está disponible.")
                featured_slots = validate_featured_slots(
                    featured_slots,
                    plan["max_businesses"],
                )
                plan_amount = get_pricing_amount(connection, "plan", 30, plan_id)
                featured_unit_price = get_pricing_amount(
                    connection, "featured_monthly", 30
                )
            if connection.execute("SELECT 1 FROM users WHERE email = ?", (normalized_email,)).fetchone():
                self.send_json(HTTPStatus.CONFLICT, {"error": "Ya existe una cuenta con ese correo."})
                return
            connection.execute(
                """
                INSERT INTO users (id, email, full_name, phone, address, password_hash)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    client["id"],
                    client["email"],
                    client["full_name"],
                    client["phone"],
                    client["address"],
                    encode_password(password),
                ),
            )
            connection.execute(
                "INSERT INTO user_roles (user_id, role) VALUES (?, 'publisher')",
                (client["id"],),
            )
            if site_mode == "paid":
                connection.execute(
                    """
                    INSERT INTO client_plan_assignments (
                      id, client_id, plan_id, payment_method, featured_slots,
                      quoted_plan_amount_clp, quoted_featured_unit_price_clp
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        client["id"],
                        plan_id,
                        payment_method,
                        featured_slots,
                        plan_amount,
                        featured_unit_price,
                    ),
                )
        client["plan_id"] = plan_id if site_mode == "paid" else ""
        client["payment_method"] = payment_method if site_mode == "paid" else ""
        client["featured_slots"] = featured_slots
        client["site_mode"] = site_mode
        self.send_json(HTTPStatus.CREATED, {"client": client})

    def handle_record_client_payment(self, path):
        prefix = "/api/admin/clients/"
        client_id = unquote(path[len(prefix):-len("/payments")])
        if not client_id or "/" in client_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Cliente no encontrado."})
            return
        payload = self.read_json()
        paid_at = payload.get("paid_at", "")
        payment_method = payload.get("payment_method", "")
        if not isinstance(paid_at, str):
            raise ValueError("Ingresa la fecha en que se recibi? el pago.")
        try:
            paid_date = datetime.strptime(paid_at, "%Y-%m-%d").date()
        except ValueError as error:
            raise ValueError("La fecha de pago debe tener formato v?lido (AAAA-MM-DD).") from error
        if paid_date > datetime.now().date():
            raise ValueError("La fecha de pago no puede estar en el futuro.")
        if payment_method not in {"virtual", "cash"}:
            raise ValueError("Selecciona pago virtual o en efectivo.")

        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            renewal = connection.execute(
                """
                SELECT plans.id, plans.max_businesses,
                       client_plan_requests.featured_slots,
                       client_plan_requests.quoted_plan_amount_clp,
                       client_plan_requests.quoted_featured_unit_price_clp
                FROM client_plan_requests
                JOIN plans ON plans.id = client_plan_requests.plan_id
                JOIN users ON users.id = client_plan_requests.client_id
                JOIN user_roles ON user_roles.user_id = users.id AND user_roles.role = 'publisher'
                WHERE users.id = ? AND users.is_active = 1 AND plans.is_active = 1
                """,
                (client_id,),
            ).fetchone()
            if renewal:
                plan = renewal
            else:
                plan = connection.execute(
                    """
                    SELECT plans.id, plans.max_businesses,
                           assignments.featured_slots,
                           assignments.quoted_plan_amount_clp,
                           assignments.quoted_featured_unit_price_clp
                FROM client_plan_assignments assignments
                JOIN plans ON plans.id = assignments.plan_id
                JOIN users ON users.id = assignments.client_id
                JOIN user_roles ON user_roles.user_id = users.id AND user_roles.role = 'publisher'
                WHERE users.id = ? AND users.is_active = 1 AND plans.is_active = 1
                """,
                    (client_id,),
                ).fetchone()
            if not plan:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Cliente o plan activo no encontrado."})
                return
            business_count = connection.execute(
                """
                SELECT COUNT(*) FROM businesses
                WHERE owner_id = ? AND status != 'archived'
                """,
                (client_id,),
            ).fetchone()[0]
            if business_count > plan["max_businesses"]:
                raise ValueError(
                    "El plan seleccionado permite {} publicaciones, pero el cliente tiene {}.".format(
                        plan["max_businesses"], business_count
                    )
                )
            total_amount = (
                plan["quoted_plan_amount_clp"]
                + plan["featured_slots"]
                * plan["quoted_featured_unit_price_clp"]
            )
            if renewal:
                current_assignment = connection.execute(
                    """
                    SELECT plan_id FROM client_plan_assignments
                    WHERE client_id = ?
                    """,
                    (client_id,),
                ).fetchone()
                if not current_assignment:
                    raise ValueError("El cliente no tiene un plan asignado.")
                connection.execute(
                    """
                    UPDATE client_plan_assignments
                    SET plan_id = ?, featured_slots = ?, payment_method = ?,
                        quoted_plan_amount_clp = ?,
                        quoted_featured_unit_price_clp = ?,
                        created_at = CASE
                          WHEN plan_id != ? THEN CURRENT_TIMESTAMP
                          ELSE created_at
                        END
                    WHERE client_id = ?
                    """,
                    (
                        plan["id"],
                        plan["featured_slots"],
                        payment_method,
                        plan["quoted_plan_amount_clp"],
                        plan["quoted_featured_unit_price_clp"],
                        plan["id"],
                        client_id,
                    ),
                )
            payment_id = str(uuid.uuid4())
            connection.execute(
                """
                INSERT INTO payments (
                  id, owner_id, plan_id, amount_clp, status, payment_method,
                  featured_slots, featured_unit_price_clp, paid_at
                )
                VALUES (?, ?, ?, ?, 'approved', ?, ?, ?, ?)
                """,
                (
                    payment_id,
                    client_id,
                    plan["id"],
                    total_amount,
                    payment_method,
                    plan["featured_slots"],
                    plan["quoted_featured_unit_price_clp"],
                    paid_date.isoformat() + "T00:00:00",
                ),
            )
            if renewal:
                connection.execute(
                    "DELETE FROM client_plan_requests WHERE client_id = ?",
                    (client_id,),
                )
            owner_featured_count = connection.execute(
                """
                SELECT COUNT(*) FROM businesses
                WHERE owner_id = ? AND featured_by_owner = 1
                """,
                (client_id,),
            ).fetchone()[0]
            if owner_featured_count > plan["featured_slots"]:
                connection.execute(
                    """
                    UPDATE businesses SET featured_by_owner = 0
                    WHERE owner_id = ?
                    """,
                    (client_id,),
                )
            synchronize_membership_publications(connection, client_id)
            membership = get_client_membership(connection, client_id)
        self.send_json(
            HTTPStatus.CREATED,
            {
                "payment_id": payment_id,
                "amount_clp": total_amount,
                "membership": {
                    "is_paid": membership["is_paid"],
                    "paid_at": membership["paid_at"],
                    "expires_on": membership["expires_on"],
                    "days_remaining": membership["days_remaining"],
                },
            },
        )

    def handle_update_publication(self, path):
        business_id = unquote(path.removeprefix("/api/admin/publications/"))
        if not business_id or "/" in business_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Publicación no encontrada."})
            return
        payload = self.read_json()
        status = payload.get("status")
        if status is not None and status not in {"active", "suspended", "archived"}:
            raise ValueError("El estado solicitado no es válido.")
        if "featured_by_admin" in payload and type(payload["featured_by_admin"]) is not bool:
            raise ValueError("La selección de Destacados de Administración no es válida.")
        editing_content = "name" in payload
        fields = validate_publication_fields(payload, allow_incomplete=True) if editing_content else None
        category_id = payload.get("category_id") if editing_content else None
        if editing_content and (not isinstance(category_id, str) or not category_id):
            raise ValueError("Selecciona una categoría para la ficha.")
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with connect_database() as connection:
            business = connection.execute(
                """
                SELECT businesses.owner_id, businesses.status,
                       businesses.latitude, businesses.longitude,
                       businesses.cover_image_url,
                       EXISTS (
                         SELECT 1 FROM user_roles admin_roles
                         WHERE admin_roles.user_id = businesses.owner_id
                           AND admin_roles.role = 'admin'
                       ) AS owner_is_admin
                FROM businesses
                WHERE businesses.id = ?
                """,
                (business_id,),
            ).fetchone()
            if not business:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Publicación no encontrada."})
                return
            next_status = status or business["status"]
            if next_status == "active" and editing_content:
                fields = validate_publication_fields(payload)
            elif (
                status == "active"
                and business["status"] == "draft"
                and (
                    business["latitude"] is None
                    or business["longitude"] is None
                    or not business["cover_image_url"]
                )
            ):
                self.send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": "Completa la portada y la ubicación antes de publicar."},
                )
                return
            if (
                status == "active"
                and business["owner_id"]
                and not business["owner_is_admin"]
            ):
                membership = get_client_membership(connection, business["owner_id"])
                if not membership or not membership["is_paid"]:
                    self.send_json(
                        HTTPStatus.CONFLICT,
                        {"error": "No se puede publicar: el plan del cliente no está pagado y vigente."},
                    )
                    return
            if "featured_by_admin" in payload and status is None and not editing_content:
                result = connection.execute(
                    """
                    UPDATE businesses
                    SET featured_by_admin = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (int(payload["featured_by_admin"]), business_id),
                )
            elif editing_content:
                category = connection.execute(
                    "SELECT id FROM categories WHERE id = ? AND is_active = 1",
                    (category_id,),
                ).fetchone()
                if not category:
                    raise ValueError("La categoría seleccionada no está disponible.")
                photos = fields["photos"]
                result = connection.execute(
                    """
                    UPDATE businesses
                    SET category_id = ?, name = ?, description = ?, address = ?,
                        phone = ?, email = ?, whatsapp_phone = ?, latitude = ?, longitude = ?,
                        logo_url = ?, cover_image_url = ?, gallery_urls_json = ?, social_links_json = ?,
                        status = ?,
                        suspension_reason = CASE
                          WHEN ? = 'suspended' THEN 'admin'
                          ELSE ''
                        END,
                        published_at = CASE
                          WHEN ? = 'active' THEN COALESCE(published_at, ?)
                          ELSE published_at
                        END,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        category_id,
                        fields["name"],
                        fields["description"],
                        fields["address"],
                        fields["phone"],
                        fields["email"],
                        fields["whatsapp_phone"],
                        fields["latitude"],
                        fields["longitude"],
                        fields["logo_url"],
                        fields["cover_image_url"],
                        json.dumps(photos),
                        json.dumps(fields["social_links"]),
                        next_status,
                        next_status,
                        next_status,
                        now,
                        business_id,
                    ),
                )
            else:
                result = connection.execute(
                    """
                    UPDATE businesses
                    SET status = ?,
                        suspension_reason = CASE
                          WHEN ? = 'suspended' THEN 'admin'
                          ELSE ''
                        END,
                        published_at = CASE
                          WHEN ? = 'active' THEN COALESCE(published_at, ?)
                          ELSE published_at
                        END,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (next_status, next_status, next_status, now, business_id),
                )
        if result.rowcount == 0:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Publicación no encontrada."})
            return
        self.send_json(HTTPStatus.OK, {"id": business_id, "status": next_status})

    def handle_delete_publication(self, path):
        publication_id = unquote(path.removeprefix("/api/admin/publications/"))
        if not publication_id or "/" in publication_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Publicación no encontrada."})
            return
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            publication = connection.execute(
                "SELECT id FROM businesses WHERE id = ?",
                (publication_id,),
            ).fetchone()
            if not publication:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Publicación no encontrada."})
                return
            remove_business_from_featured_promotions(connection, publication_id)
            result = connection.execute(
                "DELETE FROM businesses WHERE id = ?",
                (publication_id,),
            )
        if result.rowcount == 0:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Publicación no encontrada."})
            return
        self.send_json(HTTPStatus.OK, {"id": publication_id, "deleted": True})

    def handle_delete_account_publication(self, path, user):
        publication_id = unquote(path.removeprefix("/api/account/publications/"))
        if not publication_id or "/" in publication_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Publicación no encontrada."})
            return
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            publication = connection.execute(
                "SELECT id FROM businesses WHERE id = ? AND owner_id = ?",
                (publication_id, user["id"]),
            ).fetchone()
            if not publication:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Publicación no encontrada."})
                return
            remove_business_from_featured_promotions(connection, publication_id)
            result = connection.execute(
                "DELETE FROM businesses WHERE id = ? AND owner_id = ?",
                (publication_id, user["id"]),
            )
        if result.rowcount == 0:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Publicación no encontrada."})
            return
        self.send_json(HTTPStatus.OK, {"id": publication_id, "deleted": True})

    def handle_create_account_publication(self, user):
        payload = self.read_json()
        category_id = payload.get("category_id", "")
        if not isinstance(category_id, str) or not category_id:
            raise ValueError("Selecciona una categoría para la ficha.")
        fields = validate_publication_fields(payload)
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            site_mode = get_site_mode(connection)
            membership = (
                get_client_membership(connection, user["id"])
                if site_mode == "paid"
                else None
            )
            if site_mode == "paid" and (
                not membership or not membership["is_paid"]
            ):
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {"error": "Registra y confirma el pago de un plan vigente antes de enviar publicaciones."},
                )
                return
            business_count = connection.execute(
                "SELECT COUNT(*) FROM businesses WHERE owner_id = ? AND status != 'archived'",
                (user["id"],),
            ).fetchone()[0]
            business_limit = (
                membership["max_businesses"]
                if site_mode == "paid" and membership
                else 1
            )
            if business_count >= business_limit:
                limit_error = (
                    "El modo gratuito permite una sola publicación por cuenta."
                    if site_mode == "free"
                    else "Tu plan permite hasta {} publicaciones activas o en revisión.".format(
                        business_limit
                    )
                )
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {"error": limit_error},
                )
                return
            publication_id = insert_publication(
                connection,
                user["id"],
                category_id,
                fields,
                "pending_review",
            )
        self.send_json(
            HTTPStatus.CREATED,
            {"publication": {"id": publication_id, "name": fields["name"], "status": "pending_review"}},
        )

    def handle_update_account_publication(self, user, path):
        publication_id = unquote(path.removeprefix("/api/account/publications/"))
        if not publication_id or "/" in publication_id:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Publicación no encontrada."})
            return
        payload = self.read_json()
        category_id = payload.get("category_id", "")
        if not isinstance(category_id, str) or not category_id:
            raise ValueError("Selecciona una categoría para la ficha.")
        fields = validate_publication_fields(payload)
        with connect_database() as connection:
            business = connection.execute(
                "SELECT status FROM businesses WHERE id = ? AND owner_id = ?",
                (publication_id, user["id"]),
            ).fetchone()
            if not business or business["status"] == "archived":
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Publicación no encontrada."})
                return
            category = connection.execute(
                "SELECT id FROM categories WHERE id = ? AND is_active = 1",
                (category_id,),
            ).fetchone()
            if not category:
                raise ValueError("La categoría seleccionada no está disponible.")
            next_status = "pending_review" if business["status"] in {"active", "pending_review"} else business["status"]
            photos = fields["photos"]
            connection.execute(
                """
                UPDATE businesses
                SET category_id = ?, name = ?, description = ?, address = ?,
                    phone = ?, email = ?, whatsapp_phone = ?, latitude = ?, longitude = ?,
                    logo_url = ?, cover_image_url = ?, gallery_urls_json = ?, social_links_json = ?,
                    status = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND owner_id = ?
                """,
                (
                    category_id,
                    fields["name"],
                    fields["description"],
                    fields["address"],
                    fields["phone"],
                    fields["email"],
                    fields["whatsapp_phone"],
                    fields["latitude"],
                    fields["longitude"],
                    fields["logo_url"],
                    fields["cover_image_url"],
                    json.dumps(photos),
                    json.dumps(fields["social_links"]),
                    next_status,
                    publication_id,
                    user["id"],
                ),
            )
        self.send_json(HTTPStatus.OK, {"id": publication_id, "status": next_status})

    def handle_update_account(self, user):
        payload = self.read_json()
        full_name = payload.get("full_name", "")
        email = payload.get("email", "")
        phone = payload.get("phone", "")
        address = payload.get("address", "")
        normalized_email = email.strip().lower() if isinstance(email, str) else ""
        if not isinstance(full_name, str) or not full_name.strip() or len(full_name.strip()) > 120:
            raise ValueError("El nombre es obligatorio y no puede superar 120 caracteres.")
        if len(normalized_email) > 254 or not EMAIL_PATTERN.fullmatch(normalized_email):
            raise ValueError("Ingresa un correo electrónico válido.")
        if not isinstance(phone, str) or len(phone.strip()) > 40:
            raise ValueError("El teléfono no puede superar 40 caracteres.")
        if not isinstance(address, str) or len(address.strip()) > 255:
            raise ValueError("La dirección no puede superar 255 caracteres.")
        with connect_database() as connection:
            duplicate = connection.execute(
                "SELECT 1 FROM users WHERE email = ? AND id != ?",
                (normalized_email, user["id"]),
            ).fetchone()
            if duplicate:
                raise ValueError("Ya existe una cuenta con ese correo electrónico.")
            result = connection.execute(
                """
                UPDATE users
                SET full_name = ?, email = ?, phone = ?, address = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND is_active = 1
                """,
                (full_name.strip(), normalized_email, phone.strip(), address.strip(), user["id"]),
            )
        if result.rowcount == 0:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "La cuenta no está disponible."})
            return
        self.send_json(
            HTTPStatus.OK,
            {
                "client": {
                    "id": user["id"],
                    "full_name": full_name.strip(),
                    "email": normalized_email,
                    "phone": phone.strip(),
                    "address": address.strip(),
                }
            },
        )

    def handle_create_publication(self):
        payload = self.read_json()
        owner_id = payload.get("owner_id", "")
        category_id = payload.get("category_id", "")
        if not isinstance(owner_id, str) or not owner_id:
            raise ValueError("Selecciona el cliente propietario de la ficha.")
        if not isinstance(category_id, str) or not category_id:
            raise ValueError("Selecciona una categoría para la ficha.")
        fields = validate_publication_fields(payload, allow_incomplete=True)
        publication_id = str(uuid.uuid4())
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            owner = connection.execute(
                """
                SELECT users.id,
                       EXISTS (
                         SELECT 1 FROM user_roles admin_roles
                         WHERE admin_roles.user_id = users.id
                           AND admin_roles.role = 'admin'
                       ) AS is_admin
                FROM users
                JOIN user_roles ON user_roles.user_id = users.id
                WHERE users.id = ? AND users.is_active = 1 AND user_roles.role = 'publisher'
                """,
                (owner_id,),
            ).fetchone()
            if not owner:
                raise ValueError("El cliente seleccionado no tiene una cuenta comercial válida.")
            if not owner["is_admin"]:
                site_mode = get_site_mode(connection)
                membership = (
                    get_client_membership(connection, owner_id)
                    if site_mode == "paid"
                    else None
                )
                if site_mode == "paid" and not membership:
                    raise ValueError("El cliente debe tener un plan asignado antes de crear publicaciones.")
                existing_count = connection.execute(
                    "SELECT COUNT(*) FROM businesses WHERE owner_id = ? AND status != 'archived'",
                    (owner_id,),
                ).fetchone()[0]
                business_limit = (
                    membership["max_businesses"]
                    if site_mode == "paid" and membership
                    else 1
                )
                if existing_count >= business_limit:
                    self.send_json(
                        HTTPStatus.CONFLICT,
                        {
                            "error": "El plan del cliente permite hasta {} publicaciones.".format(
                                business_limit
                            )
                        },
                    )
                    return
            publication_id = insert_publication(
                connection,
                owner_id,
                category_id,
                fields,
                "draft",
            )
        self.send_json(
            HTTPStatus.CREATED,
            {
                "publication": {
                    "id": publication_id,
                    "name": fields["name"],
                    "status": "draft",
                    "photos": fields["photos"],
                    "social_links": fields["social_links"],
                    "whatsapp_phone": fields["whatsapp_phone"],
                }
            },
        )

    def handle_upload_account_business_image(self, user):
        self.handle_upload_business_image()

    def handle_create_category(self):
        payload = self.read_json()
        name = payload.get("name", "")
        eyebrow = payload.get("eyebrow", "")
        image_url = payload.get("image_url", "")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
            raise ValueError("El nombre de la categoría es obligatorio y no puede superar 80 caracteres.")
        if not isinstance(eyebrow, str) or len(eyebrow.strip()) > 80:
            raise ValueError("El texto secundario no puede superar 80 caracteres.")
        if not isinstance(image_url, str) or len(image_url.strip()) > 2048:
            raise ValueError("La dirección de la imagen no es válida.")
        image_url = image_url.strip()
        parsed_image_url = urlsplit(image_url)
        if image_url.startswith("/uploads/categories/"):
            if not re.fullmatch(r"/uploads/categories/[a-f0-9]{32}\.(?:jpg|png|webp)", image_url):
                raise ValueError("La imagen cargada no es válida.")
            image_path = (ROOT / image_url.lstrip("/")).resolve()
            try:
                image_path.relative_to((ROOT / "uploads" / "categories").resolve())
            except ValueError as error:
                raise ValueError("La imagen cargada no es válida.") from error
            if not image_path.is_file():
                raise ValueError("La imagen cargada ya no está disponible.")
        elif (
            parsed_image_url.scheme not in ("http", "https")
            or not parsed_image_url.netloc
            or parsed_image_url.username
            or parsed_image_url.password
        ):
            raise ValueError("Agrega una imagen válida.")

        category = {
            "id": str(uuid.uuid4()),
            "name": name.strip(),
            "eyebrow": eyebrow.strip(),
            "image": image_url,
        }
        with connect_database() as connection:
            order = connection.execute(
                "SELECT COALESCE(MAX(sort_order), 0) + 1 FROM categories"
            ).fetchone()[0]
            connection.execute(
                """
                INSERT INTO categories (id, name, eyebrow, image_url, sort_order)
                VALUES (?, ?, ?, ?, ?)
                """,
                (category["id"], category["name"], category["eyebrow"], category["image"], order),
            )
        self.send_json(HTTPStatus.CREATED, {"category": category})

    def read_image_upload(self, allow_gif=False):
        image_extensions = {
            "image/jpeg": (".jpg", b"\xff\xd8\xff"),
            "image/png": (".png", b"\x89PNG\r\n\x1a\n"),
            "image/webp": (".webp", None),
        }
        if allow_gif:
            image_extensions["image/gif"] = (".gif", (b"GIF87a", b"GIF89a"))
        content_type = self.headers.get_content_type()
        image_format = image_extensions.get(content_type)
        if not image_format:
            allowed_formats = "GIF, JPG, PNG o WebP" if allow_gif else "JPG, PNG o WebP"
            raise ValueError("La imagen debe ser {}.".format(allowed_formats))
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValueError("El tamaño de la imagen no es válido.") from error
        if not 1 <= length <= 10 * 1024 * 1024:
            raise ValueError("La imagen debe pesar hasta 10 MB.")

        image_data = self.rfile.read(length)
        if len(image_data) != length:
            raise ValueError("No se pudo recibir la imagen completa.")
        extension, signature = image_format
        if isinstance(signature, tuple):
            signature_matches = image_data.startswith(signature)
        else:
            signature_matches = not signature or image_data.startswith(signature)
        if not signature_matches:
            raise ValueError("El archivo no coincide con el formato de imagen seleccionado.")
        if content_type == "image/webp" and (
            len(image_data) < 12
            or image_data[:4] != b"RIFF"
            or image_data[8:12] != b"WEBP"
        ):
            raise ValueError("El archivo no coincide con el formato de imagen seleccionado.")
        return extension, image_data

    def handle_upload_category_image(self):
        extension, image_data = self.read_image_upload()
        extension, image_data, thumbnail_data = process_image_upload(extension, image_data)
        image_url, thumbnail_url = store_image_upload(
            "categories", extension, image_data, thumbnail_data
        )
        self.send_json(
            HTTPStatus.CREATED,
            {"image_url": image_url, "thumbnail_url": thumbnail_url},
        )

    def handle_upload_business_image(self):
        extension, image_data = self.read_image_upload()
        extension, image_data, thumbnail_data = process_image_upload(extension, image_data)
        image_url, thumbnail_url = store_image_upload(
            "businesses", extension, image_data, thumbnail_data
        )
        self.send_json(
            HTTPStatus.CREATED,
            {"image_url": image_url, "thumbnail_url": thumbnail_url},
        )

    def handle_upload_business_cover_image(self):
        extension, image_data = self.read_image_upload(allow_gif=True)
        image_dimensions(image_data, extension)
        extension, image_data, thumbnail_data = process_image_upload(extension, image_data)
        image_url, thumbnail_url = store_image_upload(
            "businesses", extension, image_data, thumbnail_data
        )
        self.send_json(
            HTTPStatus.CREATED,
            {"image_url": image_url, "thumbnail_url": thumbnail_url},
        )

    def handle_save_map(self, user):
        payload = self.read_json()
        latitude = payload.get("latitude")
        longitude = payload.get("longitude")
        zoom = payload.get("zoom", 17)
        map_type = payload.get("map_type", "satellite")
        if (
            isinstance(latitude, bool)
            or not isinstance(latitude, (float, int))
            or not -90 <= latitude <= 90
            or isinstance(longitude, bool)
            or not isinstance(longitude, (float, int))
            or not -180 <= longitude <= 180
            or isinstance(zoom, bool)
            or not isinstance(zoom, int)
            or not 3 <= zoom <= 21
            or map_type not in MAP_TYPES
        ):
            raise ValueError("Coordenadas, zoom o tipo de mapa fuera de rango.")

        map_reference = {
            "latitude": latitude,
            "longitude": longitude,
            "zoom": zoom,
            "map_type": map_type,
        }
        with connect_database() as connection:
            connection.execute(
                """
                INSERT INTO site_settings (key, value_json, updated_by)
                VALUES ('map_reference', ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                  value_json = excluded.value_json,
                  updated_by = excluded.updated_by,
                  updated_at = CURRENT_TIMESTAMP
                """,
                (json.dumps(map_reference), user["id"]),
            )
        self.send_json(HTTPStatus.OK, {"mapReference": map_reference})

    def handle_admin_motion_media(self):
        with connect_database() as connection:
            rows = connection.execute(
                """
                SELECT id, media_type, media_url, target_url, title, created_at
                FROM motion_media
                ORDER BY created_at DESC, id DESC
                """
            ).fetchall()
        self.send_json(
            HTTPStatus.OK,
            {
                "items": [map_motion_media(row) for row in rows],
                "maxItems": MOTION_MEDIA_MAX_ITEMS,
                "maxFileSize": MOTION_MEDIA_MAX_BYTES,
            },
        )

    def handle_admin_site_popups(self):
        with connect_database() as connection:
            rows = connection.execute(
                """
                SELECT id, title, image_url, thumbnail_url, created_at
                FROM site_popups
                ORDER BY display_order, id
                """
            ).fetchall()
        self.send_json(
            HTTPStatus.OK,
            {
                "items": [
                    {
                        "id": row["id"],
                        "title": row["title"],
                        "image_url": row["image_url"],
                        "thumbnail_url": row["thumbnail_url"],
                        "created_at": row["created_at"],
                    }
                    for row in rows
                ],
                "maxItems": SITE_POPUP_MAX_ITEMS,
                "maxFileSize": SITE_POPUP_MAX_BYTES,
            },
        )

    def handle_create_site_popup(self):
        formats = {
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
            "image/gif": ".gif",
        }
        content_type = self.headers.get_content_type()
        extension = formats.get(content_type)
        if not extension:
            raise ValueError("Solo se permiten imágenes JPG, PNG, WebP o GIF.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValueError("El tamaño de la imagen no es válido.") from error
        if not 1 <= length <= SITE_POPUP_MAX_BYTES:
            raise ValueError("La imagen debe pesar como máximo 10 MB.")
        image_data = self.rfile.read(length)
        if len(image_data) != length:
            raise ValueError("No se pudo recibir la imagen completa.")
        extension, image_data, thumbnail_data = process_image_upload(extension, image_data)

        title = re.sub(r"\s+", " ", unquote(self.headers.get("X-Popup-Title", "")).strip())
        if len(title) > 120:
            raise ValueError("El nombre del popup debe tener hasta 120 caracteres.")

        popup_id = uuid.uuid4().hex
        image_url = "/uploads/site-popups/{}{}".format(popup_id, extension)
        image_path = ROOT / image_url.lstrip("/")
        thumbnail_path = image_path.with_name("{}.thumb.webp".format(popup_id))
        image_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with connect_database() as connection:
                connection.execute("BEGIN IMMEDIATE")
                count = connection.execute(
                    "SELECT COUNT(*) FROM site_popups"
                ).fetchone()[0]
                if count >= SITE_POPUP_MAX_ITEMS:
                    self.send_json(
                        HTTPStatus.CONFLICT,
                        {"error": "Ya se utilizaron los 5 espacios de popup. Elimina uno para agregar otro."},
                    )
                    return
                if not title:
                    title = "Evento destacado {}".format(count + 1)
                display_order = connection.execute(
                    "SELECT COALESCE(MAX(display_order), -1) + 1 FROM site_popups"
                ).fetchone()[0]
                image_path.write_bytes(image_data)
                thumbnail_path.write_bytes(thumbnail_data)
                connection.execute(
                    """
                    INSERT INTO site_popups (
                      id, title, image_url, thumbnail_url, display_order
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        popup_id,
                        title,
                        image_url,
                        "/uploads/site-popups/{}.thumb.webp".format(popup_id),
                        display_order,
                    ),
                )
        except (sqlite3.Error, OSError, ValueError, TypeError):
            if image_path.is_file():
                image_path.unlink()
            if thumbnail_path.is_file():
                thumbnail_path.unlink()
            raise
        self.send_json(
            HTTPStatus.CREATED,
            {
                "id": popup_id,
                "title": title,
                "image_url": image_url,
                "thumbnail_url": "/uploads/site-popups/{}.thumb.webp".format(popup_id),
            },
        )

    def handle_delete_site_popup(self, path):
        popup_id = unquote(path.rsplit("/", 1)[-1])
        if not re.fullmatch(r"[a-f0-9]{32}", popup_id):
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "El popup solicitado no es válido."})
            return
        with connect_database() as connection:
            row = connection.execute(
                """
                SELECT id, image_url
                FROM site_popups
                WHERE id = ?
                """,
                (popup_id,),
            ).fetchone()
            if not row:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró el popup."})
                return
            connection.execute("DELETE FROM site_popups WHERE id = ?", (popup_id,))
        if not SITE_POPUP_FILE_PATTERN.fullmatch(row["image_url"]):
            raise ValueError("La ruta guardada para el popup no es válida.")
        image_path = ROOT / row["image_url"].lstrip("/")
        thumbnail_path = image_path.with_name("{}.thumb.webp".format(popup_id))
        if image_path.is_file():
            image_path.unlink()
        if thumbnail_path.is_file():
            thumbnail_path.unlink()
        self.send_json(HTTPStatus.OK, {"id": popup_id})

    def handle_create_youtube_motion_media(self):
        payload = self.read_json()
        video_id = parse_youtube_video_id(payload.get("youtube_url"))
        title = payload.get("title", "Video de YouTube")
        if not isinstance(title, str) or len(title.strip()) > 120:
            raise ValueError("El título debe tener hasta 120 caracteres.")
        title = title.strip() or "Video de YouTube"
        media_id = uuid.uuid4().hex
        with connect_database() as connection:
            connection.execute("BEGIN IMMEDIATE")
            count = connection.execute("SELECT COUNT(*) FROM motion_media").fetchone()[0]
            if count >= MOTION_MEDIA_MAX_ITEMS:
                self.send_json(
                    HTTPStatus.CONFLICT,
                    {
                        "error": "El espacio ya tiene el máximo de {} contenidos.".format(
                            MOTION_MEDIA_MAX_ITEMS
                        )
                    },
                )
                return
            connection.execute(
                """
                INSERT INTO motion_media (id, media_type, media_url, title)
                VALUES (?, 'youtube', ?, ?)
                """,
                (media_id, video_id, title),
            )
            row = connection.execute(
                """
                SELECT id, media_type, media_url, target_url, title, created_at
                FROM motion_media WHERE id = ?
                """,
                (media_id,),
            ).fetchone()
        self.send_json(HTTPStatus.CREATED, {"item": map_motion_media(row)})

    def read_motion_media_upload(self):
        formats = {
            "image/gif": ("gif", ".gif"),
            "video/mp4": ("video", ".mp4"),
            "video/webm": ("video", ".webm"),
        }
        content_type = self.headers.get_content_type()
        media_format = formats.get(content_type)
        if not media_format:
            raise ValueError("Solo se permiten archivos GIF, MP4 o WebM.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValueError("El tamaño del archivo no es válido.") from error
        if not 1 <= length <= MOTION_MEDIA_MAX_BYTES:
            raise ValueError("Cada archivo debe pesar como máximo 20 MB.")
        file_data = self.rfile.read(length)
        if len(file_data) != length:
            raise ValueError("No se pudo recibir el archivo completo.")

        media_type, extension = media_format
        signatures = {
            "image/gif": file_data.startswith((b"GIF87a", b"GIF89a")),
            "video/mp4": len(file_data) >= 12 and file_data[4:8] == b"ftyp",
            "video/webm": file_data.startswith(b"\x1a\x45\xdf\xa3"),
        }
        if not signatures[content_type]:
            raise ValueError("El contenido del archivo no coincide con su formato.")
        return media_type, extension, file_data

    def handle_upload_motion_media(self):
        media_type, extension, file_data = self.read_motion_media_upload()
        title = unquote(self.headers.get("X-Media-Title", "")).strip()
        title = re.sub(r"\s+", " ", title)
        if len(title) > 120:
            raise ValueError("El título debe tener hasta 120 caracteres.")
        target_url = validate_motion_target_url(
            unquote(self.headers.get("X-Media-Target-URL", ""))
        )
        if media_type == "gif":
            extension, file_data, thumbnail_data = process_image_upload(extension, file_data)
        else:
            file_data, thumbnail_data = process_motion_video(extension, file_data)

        media_id = uuid.uuid4().hex
        media_url = "/uploads/motion/{}{}".format(media_id, extension)
        media_directory = ROOT / "uploads" / "motion"
        media_directory.mkdir(parents=True, exist_ok=True)
        media_path = media_directory / "{}{}".format(media_id, extension)
        thumbnail_path = media_directory / "{}.thumb.webp".format(media_id)
        try:
            with connect_database() as connection:
                connection.execute("BEGIN IMMEDIATE")
                count = connection.execute("SELECT COUNT(*) FROM motion_media").fetchone()[0]
                if count >= MOTION_MEDIA_MAX_ITEMS:
                    self.send_json(
                        HTTPStatus.CONFLICT,
                        {
                            "error": "El espacio ya tiene el máximo de {} contenidos.".format(
                                MOTION_MEDIA_MAX_ITEMS
                            )
                        },
                    )
                    return
                media_path.write_bytes(file_data)
                thumbnail_path.write_bytes(thumbnail_data)
                connection.execute(
                    """
                    INSERT INTO motion_media (id, media_type, media_url, target_url, title)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        media_id,
                        media_type,
                        media_url,
                        target_url if media_type == "gif" else "",
                        title or Path(self.headers.get("X-Media-Title", "Contenido")).stem,
                    ),
                )
                row = connection.execute(
                    """
                    SELECT id, media_type, media_url, target_url, title, created_at
                    FROM motion_media WHERE id = ?
                    """,
                    (media_id,),
                ).fetchone()
        except (sqlite3.Error, OSError, ValueError, TypeError):
            if media_path.is_file():
                media_path.unlink()
            if thumbnail_path.is_file():
                thumbnail_path.unlink()
            raise
        self.send_json(HTTPStatus.CREATED, {"item": map_motion_media(row)})

    def handle_delete_motion_media(self, path):
        media_id = unquote(path.rsplit("/", 1)[-1])
        if not re.fullmatch(r"[a-f0-9]{32}", media_id):
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "El contenido solicitado no es válido."})
            return
        with connect_database() as connection:
            row = connection.execute(
                """
                SELECT id, media_type, media_url
                FROM motion_media WHERE id = ?
                """,
                (media_id,),
            ).fetchone()
            if not row:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró el contenido."})
                return
            connection.execute("DELETE FROM motion_media WHERE id = ?", (media_id,))
        if row["media_type"] != "youtube":
            if not MOTION_MEDIA_FILE_PATTERN.fullmatch(row["media_url"]):
                raise ValueError("La ruta guardada para el archivo no es válida.")
            file_path = ROOT / row["media_url"].lstrip("/")
            if file_path.is_file():
                file_path.unlink()
            thumbnail_url = image_thumbnail_url(row["media_url"])
            if thumbnail_url:
                thumbnail_path = ROOT / thumbnail_url.lstrip("/")
                if thumbnail_path.is_file():
                    thumbnail_path.unlink()
        self.send_json(HTTPStatus.OK, {"id": media_id})

    def handle_static(self, path):
        relative = unquote(path.lstrip("/")) or "index.html"
        file_path = (ROOT / relative).resolve()
        allowed_roots = (
            (ROOT / "src").resolve(),
            (ROOT / "uploads" / "categories").resolve(),
            (ROOT / "uploads" / "businesses").resolve(),
            (ROOT / "uploads" / "stories").resolve(),
            (ROOT / "uploads" / "motion").resolve(),
            (ROOT / "uploads" / "site-popups").resolve(),
        )
        allowed_files = {
            (ROOT / "index.html").resolve(),
            (ROOT / "logo.png").resolve(),
            (ROOT / "logoiron.png").resolve(),
        }
        if file_path not in allowed_files:
            if not any(self.is_relative_to(file_path, allowed_root) for allowed_root in allowed_roots):
                self.send_error(HTTPStatus.NOT_FOUND)
                return
        if not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        content_type = {
            ".css": "text/css; charset=utf-8",
            ".html": "text/html; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".svg": "image/svg+xml",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
            ".gif": "image/gif",
            ".mp4": "video/mp4",
            ".webm": "video/webm",
            ".mp3": "audio/mpeg",
            ".ogg": "audio/ogg",
            ".wav": "audio/wav",
        }.get(file_path.suffix.lower(), "application/octet-stream")
        body = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    @staticmethod
    def is_relative_to(path, parent):
        try:
            path.relative_to(parent)
            return True
        except ValueError:
            return False

    def do_HEAD(self):
        if self.request_path().startswith("/api/"):
            self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)
            return
        self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)

    def do_OPTIONS(self):
        self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)


def main():
    init_local_db.initialize_database()
    host = os.environ.get("CIUDAD_HOST", "127.0.0.1")
    port = int(os.environ.get("CIUDAD_PORT", "8000"))
    server = ThreadingHTTPServer((host, port), PortalHandler)
    maintenance_stop = Event()
    maintenance_thread = Thread(
        target=membership_maintenance_loop,
        args=(maintenance_stop,),
        name="membership-maintenance",
        daemon=True,
    )
    story_cleanup_thread = Thread(
        target=story_cleanup_loop,
        args=(maintenance_stop,),
        name="story-cleanup",
        daemon=True,
    )
    maintenance_thread.start()
    story_cleanup_thread.start()
    print("Ciudad local disponible en http://{}:{}".format(host, port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor local detenido.", flush=True)
    finally:
        maintenance_stop.set()
        maintenance_thread.join(timeout=5)
        story_cleanup_thread.join(timeout=5)
        server.server_close()


if __name__ == "__main__":
    main()
