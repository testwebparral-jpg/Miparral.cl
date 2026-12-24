PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  full_name TEXT NOT NULL DEFAULT '',
  phone TEXT,
  address TEXT NOT NULL DEFAULT '',
  password_hash TEXT,
  is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  is_demo INTEGER NOT NULL DEFAULT 0 CHECK (is_demo IN (0, 1)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS user_roles (
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK (role IN ('admin', 'publisher', 'customer')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id, role)
);

CREATE TABLE IF NOT EXISTS categories (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  eyebrow TEXT NOT NULL DEFAULT '',
  image_url TEXT NOT NULL DEFAULT '',
  is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  show_in_explore INTEGER NOT NULL DEFAULT 1 CHECK (show_in_explore IN (0, 1)),
  sort_order INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS plans (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  amount_clp INTEGER NOT NULL CHECK (amount_clp >= 0),
  max_businesses INTEGER NOT NULL DEFAULT 1 CHECK (max_businesses BETWEEN 1 AND 4),
  billing_period TEXT NOT NULL DEFAULT 'month' CHECK (billing_period IN ('month', 'year')),
  features_json TEXT NOT NULL DEFAULT '[]',
  is_featured INTEGER NOT NULL DEFAULT 0 CHECK (is_featured IN (0, 1)),
  is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pricing_options (
  id TEXT PRIMARY KEY,
  price_type TEXT NOT NULL CHECK (price_type IN ('plan', 'featured_monthly', 'featured_event', 'superfeatured_banner_day')),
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
);

CREATE TABLE IF NOT EXISTS client_plan_assignments (
  id TEXT PRIMARY KEY,
  client_id TEXT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  plan_id TEXT NOT NULL REFERENCES plans(id) ON DELETE RESTRICT,
  payment_method TEXT NOT NULL CHECK (payment_method IN ('virtual', 'cash')),
  featured_slots INTEGER NOT NULL DEFAULT 0 CHECK (featured_slots BETWEEN 0 AND 4),
  quoted_plan_amount_clp INTEGER NOT NULL DEFAULT 0 CHECK (quoted_plan_amount_clp >= 0),
  quoted_featured_unit_price_clp INTEGER NOT NULL DEFAULT 0 CHECK (quoted_featured_unit_price_clp >= 0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS client_plan_requests (
  id TEXT PRIMARY KEY,
  client_id TEXT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  plan_id TEXT NOT NULL REFERENCES plans(id) ON DELETE RESTRICT,
  featured_slots INTEGER NOT NULL DEFAULT 0 CHECK (featured_slots BETWEEN 0 AND 4),
  quoted_plan_amount_clp INTEGER NOT NULL CHECK (quoted_plan_amount_clp >= 0),
  quoted_featured_unit_price_clp INTEGER NOT NULL CHECK (quoted_featured_unit_price_clp >= 0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS businesses (
  id TEXT PRIMARY KEY,
  owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  category_id TEXT NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
  name TEXT NOT NULL,
  slug TEXT NOT NULL UNIQUE,
  description TEXT NOT NULL DEFAULT '',
  promotion TEXT NOT NULL DEFAULT '',
  address TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL DEFAULT '',
  email TEXT NOT NULL DEFAULT '',
  whatsapp_phone TEXT NOT NULL DEFAULT '',
  whatsapp_message TEXT NOT NULL DEFAULT '',
  latitude REAL CHECK (latitude BETWEEN -90 AND 90),
  longitude REAL CHECK (longitude BETWEEN -180 AND 180),
  brand_color TEXT NOT NULL DEFAULT '#7a9378' CHECK (brand_color GLOB '#[0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f]'),
  logo_url TEXT NOT NULL DEFAULT '',
  cover_image_url TEXT NOT NULL DEFAULT '',
  gallery_urls_json TEXT NOT NULL DEFAULT '[]',
  social_links_json TEXT NOT NULL DEFAULT '{}',
  rating REAL NOT NULL DEFAULT 0 CHECK (rating BETWEEN 0 AND 5),
  review_count INTEGER NOT NULL DEFAULT 0 CHECK (review_count >= 0),
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'pending_review', 'active', 'suspended', 'archived')),
  suspension_reason TEXT NOT NULL DEFAULT '',
  featured_by_owner INTEGER NOT NULL DEFAULT 0 CHECK (featured_by_owner IN (0, 1)),
  featured_by_admin INTEGER NOT NULL DEFAULT 0 CHECK (featured_by_admin IN (0, 1)),
  is_demo INTEGER NOT NULL DEFAULT 0 CHECK (is_demo IN (0, 1)),
  published_at TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS businesses_owner_id_idx ON businesses(owner_id);
CREATE INDEX IF NOT EXISTS businesses_category_status_idx ON businesses(category_id, status);
CREATE INDEX IF NOT EXISTS businesses_coordinates_idx ON businesses(latitude, longitude);

CREATE TABLE IF NOT EXISTS stories (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
  owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  story_type TEXT NOT NULL CHECK (story_type IN ('text', 'image')),
  text_content TEXT NOT NULL DEFAULT '',
  image_url TEXT NOT NULL DEFAULT '',
  audio_url TEXT NOT NULL DEFAULT '',
  audio_name TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS stories_business_expiry_idx
  ON stories(business_id, expires_at);
CREATE INDEX IF NOT EXISTS stories_business_created_idx
  ON stories(business_id, created_at);
CREATE INDEX IF NOT EXISTS stories_owner_created_idx
  ON stories(owner_id, created_at);

CREATE TABLE IF NOT EXISTS story_uploads (
  id TEXT PRIMARY KEY,
  owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  media_url TEXT NOT NULL UNIQUE,
  media_type TEXT NOT NULL CHECK (media_type IN ('image', 'audio')),
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS business_customers (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
  customer_id TEXT REFERENCES users(id) ON DELETE SET NULL,
  full_name TEXT NOT NULL DEFAULT '',
  email TEXT,
  phone TEXT,
  message TEXT NOT NULL DEFAULT '',
  marketing_consent INTEGER NOT NULL DEFAULT 0 CHECK (marketing_consent IN (0, 1)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS business_reviews (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
  customer_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment TEXT NOT NULL DEFAULT '',
  is_published INTEGER NOT NULL DEFAULT 0 CHECK (is_published IN (0, 1)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (business_id, customer_id)
);

CREATE TABLE IF NOT EXISTS subscriptions (
  id TEXT PRIMARY KEY,
  business_id TEXT NOT NULL REFERENCES businesses(id) ON DELETE RESTRICT,
  owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  plan_id TEXT NOT NULL REFERENCES plans(id) ON DELETE RESTRICT,
  provider TEXT NOT NULL DEFAULT 'mercadopago',
  provider_subscription_id TEXT UNIQUE,
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active', 'past_due', 'cancelled', 'expired')),
  current_period_start TEXT,
  current_period_end TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS subscriptions_owner_id_idx ON subscriptions(owner_id);
CREATE INDEX IF NOT EXISTS subscriptions_business_id_idx ON subscriptions(business_id);

CREATE TABLE IF NOT EXISTS featured_events (
  id TEXT PRIMARY KEY,
  owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  business_id TEXT NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
  duration_days INTEGER NOT NULL CHECK (duration_days IN (1, 3, 5, 7, 14, 30)),
  amount_clp INTEGER NOT NULL CHECK (amount_clp >= 0),
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active', 'expired', 'cancelled')),
  paid_at TEXT,
  expires_at TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS featured_events_business_expiry_idx
  ON featured_events(business_id, status, expires_at);
CREATE INDEX IF NOT EXISTS featured_events_owner_created_idx
  ON featured_events(owner_id, created_at DESC);

CREATE TABLE IF NOT EXISTS event_flash_posts (
  id TEXT PRIMARY KEY,
  owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  image_url TEXT NOT NULL DEFAULT '',
  target_url TEXT NOT NULL DEFAULT '',
  duration_days INTEGER NOT NULL CHECK (duration_days IN (1, 3, 5, 7, 14, 30)),
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'expired', 'archived')),
  starts_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  created_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS event_flash_posts_status_expiry_idx
  ON event_flash_posts(status, expires_at);

CREATE TABLE IF NOT EXISTS featured_publication_requests (
  id TEXT PRIMARY KEY,
  owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  amount_clp INTEGER NOT NULL CHECK (amount_clp >= 0),
  unit_price_clp INTEGER NOT NULL CHECK (unit_price_clp >= 0),
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'active', 'expired', 'cancelled')),
  paid_at TEXT,
  expires_at TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS featured_publication_requests_owner_status_idx
  ON featured_publication_requests(owner_id, status, expires_at);

CREATE TABLE IF NOT EXISTS featured_publication_request_items (
  request_id TEXT NOT NULL REFERENCES featured_publication_requests(id) ON DELETE CASCADE,
  business_id TEXT NOT NULL REFERENCES businesses(id) ON DELETE RESTRICT,
  PRIMARY KEY (request_id, business_id)
);

CREATE INDEX IF NOT EXISTS featured_publication_request_items_business_idx
  ON featured_publication_request_items(business_id, request_id);

CREATE TABLE IF NOT EXISTS superfeatured_banners (
  id TEXT PRIMARY KEY,
  owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  title TEXT NOT NULL,
  brief TEXT NOT NULL DEFAULT '',
  image_url TEXT NOT NULL DEFAULT '',
  thumbnail_url TEXT NOT NULL DEFAULT '',
  target_url TEXT NOT NULL DEFAULT '',
  duration_days INTEGER NOT NULL CHECK (duration_days > 0),
  daily_rate_clp INTEGER NOT NULL CHECK (daily_rate_clp >= 0),
  amount_clp INTEGER NOT NULL CHECK (amount_clp >= 0),
  content_mode TEXT NOT NULL DEFAULT 'admin' CHECK (content_mode IN ('admin', 'customer')),
  is_admin_created INTEGER NOT NULL DEFAULT 0 CHECK (is_admin_created IN (0, 1)),
  status TEXT NOT NULL CHECK (status IN ('pending_payment', 'pending_design', 'pending_review', 'active', 'rejected', 'expired', 'cancelled')),
  paid_at TEXT,
  starts_at TEXT,
  expires_at TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS superfeatured_banners_owner_created_idx
  ON superfeatured_banners(owner_id, created_at DESC);
CREATE INDEX IF NOT EXISTS superfeatured_banners_status_expiry_idx
  ON superfeatured_banners(status, expires_at);

CREATE TABLE IF NOT EXISTS payments (
  id TEXT PRIMARY KEY,
  owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  business_id TEXT REFERENCES businesses(id) ON DELETE SET NULL,
  subscription_id TEXT REFERENCES subscriptions(id) ON DELETE SET NULL,
  plan_id TEXT REFERENCES plans(id) ON DELETE SET NULL,
  featured_event_id TEXT REFERENCES featured_events(id) ON DELETE SET NULL,
  featured_publication_request_id TEXT REFERENCES featured_publication_requests(id) ON DELETE SET NULL,
  superfeatured_banner_id TEXT REFERENCES superfeatured_banners(id) ON DELETE SET NULL,
  provider TEXT NOT NULL DEFAULT 'mercadopago',
  provider_payment_id TEXT UNIQUE,
  amount_clp INTEGER NOT NULL CHECK (amount_clp >= 0),
  currency TEXT NOT NULL DEFAULT 'CLP' CHECK (currency = 'CLP'),
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected', 'refunded', 'cancelled')),
  payment_method TEXT NOT NULL DEFAULT 'virtual' CHECK (payment_method IN ('virtual', 'cash')),
  featured_slots INTEGER NOT NULL DEFAULT 0 CHECK (featured_slots BETWEEN 0 AND 4),
  featured_unit_price_clp INTEGER NOT NULL DEFAULT 0 CHECK (featured_unit_price_clp >= 0),
  paid_at TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS payments_owner_created_idx ON payments(owner_id, created_at DESC);
CREATE INDEX IF NOT EXISTS payments_business_created_idx ON payments(business_id, created_at DESC);

CREATE TABLE IF NOT EXISTS membership_reminders (
  payment_id TEXT NOT NULL REFERENCES payments(id) ON DELETE CASCADE,
  reminder_date TEXT NOT NULL,
  sent_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (payment_id, reminder_date)
);

CREATE TABLE IF NOT EXISTS site_settings (
  key TEXT PRIMARY KEY,
  value_json TEXT NOT NULL,
  updated_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS sessions_user_id_idx ON sessions(user_id);

CREATE TABLE IF NOT EXISTS google_identities (
  google_sub TEXT PRIMARY KEY,
  user_id TEXT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS google_oauth_states (
  state_hash TEXT PRIMARY KEY,
  nonce_hash TEXT NOT NULL,
  mode TEXT NOT NULL CHECK (mode IN ('login', 'register')),
  registration_draft_json TEXT NOT NULL DEFAULT '{}',
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS google_registration_tokens (
  token_hash TEXT PRIMARY KEY,
  google_sub TEXT NOT NULL,
  email TEXT NOT NULL,
  full_name TEXT NOT NULL DEFAULT '',
  registration_draft_json TEXT NOT NULL DEFAULT '{}',
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS password_reset_tokens (
  token_hash TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS password_reset_tokens_user_id_idx
  ON password_reset_tokens(user_id);

CREATE TABLE IF NOT EXISTS password_reset_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email_hash TEXT NOT NULL,
  ip_hash TEXT NOT NULL,
  requested_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS password_reset_requests_email_time_idx
  ON password_reset_requests(email_hash, requested_at);

CREATE INDEX IF NOT EXISTS password_reset_requests_ip_time_idx
  ON password_reset_requests(ip_hash, requested_at);

CREATE TABLE IF NOT EXISTS login_attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email_hash TEXT NOT NULL,
  ip_hash TEXT NOT NULL,
  attempted_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS login_attempts_email_ip_time_idx
  ON login_attempts(email_hash, ip_hash, attempted_at);

CREATE INDEX IF NOT EXISTS login_attempts_ip_time_idx
  ON login_attempts(ip_hash, attempted_at);

CREATE TABLE IF NOT EXISTS motion_media (
  id TEXT PRIMARY KEY,
  media_type TEXT NOT NULL CHECK (media_type IN ('gif', 'video', 'youtube')),
  media_url TEXT NOT NULL,
  target_url TEXT NOT NULL DEFAULT '',
  title TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS site_popups (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  image_url TEXT NOT NULL,
  thumbnail_url TEXT NOT NULL,
  display_order INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS motion_media_created_at_idx
  ON motion_media(created_at, id);
