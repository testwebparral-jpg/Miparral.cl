create type public.app_role as enum ('admin', 'publisher', 'customer');
create type public.business_status as enum ('draft', 'pending_review', 'active', 'suspended', 'archived');
create type public.billing_status as enum ('pending', 'active', 'past_due', 'cancelled', 'expired');
create type public.payment_status as enum ('pending', 'approved', 'rejected', 'refunded', 'cancelled');

create table public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text not null default '',
  phone text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.user_roles (
  user_id uuid not null references auth.users(id) on delete cascade,
  role public.app_role not null,
  created_at timestamptz not null default now(),
  primary key (user_id, role)
);

create table public.categories (
  id uuid primary key default gen_random_uuid(),
  slug text not null unique,
  name text not null,
  eyebrow text not null default '',
  image_url text not null default '',
  is_active boolean not null default true,
  sort_order integer not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.plans (
  id uuid primary key default gen_random_uuid(),
  slug text not null unique,
  name text not null,
  description text not null default '',
  amount_clp bigint not null check (amount_clp >= 0),
  billing_period text not null default 'month' check (billing_period in ('month', 'year')),
  features jsonb not null default '[]'::jsonb,
  is_featured boolean not null default false,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.businesses (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete restrict,
  category_id uuid not null references public.categories(id) on delete restrict,
  name text not null,
  slug text not null unique,
  description text not null default '',
  promotion text not null default '',
  address text not null default '',
  phone text not null default '',
  whatsapp_phone text not null default '',
  whatsapp_message text not null default '',
  latitude double precision not null check (latitude between -90 and 90),
  longitude double precision not null check (longitude between -180 and 180),
  brand_color text not null default '#7a9378' check (brand_color ~ '^#[0-9A-Fa-f]{6}$'),
  logo_url text not null default '',
  cover_image_url text not null default '',
  gallery_urls text[] not null default '{}',
  social_links jsonb not null default '{}'::jsonb,
  status public.business_status not null default 'draft',
  published_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index businesses_owner_id_idx on public.businesses(owner_id);
create index businesses_category_status_idx on public.businesses(category_id, status);
create index businesses_coordinates_idx on public.businesses(latitude, longitude);

create table public.business_customers (
  id uuid primary key default gen_random_uuid(),
  business_id uuid not null references public.businesses(id) on delete cascade,
  customer_id uuid references auth.users(id) on delete set null,
  full_name text not null default '',
  email text,
  phone text,
  message text not null default '',
  marketing_consent boolean not null default false,
  created_at timestamptz not null default now()
);

create index business_customers_business_id_idx on public.business_customers(business_id);
create index business_customers_customer_id_idx on public.business_customers(customer_id);

create table public.business_reviews (
  id uuid primary key default gen_random_uuid(),
  business_id uuid not null references public.businesses(id) on delete cascade,
  customer_id uuid not null references auth.users(id) on delete cascade,
  rating smallint not null check (rating between 1 and 5),
  comment text not null default '',
  is_published boolean not null default false,
  created_at timestamptz not null default now(),
  unique (business_id, customer_id)
);

create table public.subscriptions (
  id uuid primary key default gen_random_uuid(),
  business_id uuid not null references public.businesses(id) on delete restrict,
  owner_id uuid not null references auth.users(id) on delete restrict,
  plan_id uuid not null references public.plans(id) on delete restrict,
  provider text not null default 'mercadopago',
  provider_subscription_id text unique,
  status public.billing_status not null default 'pending',
  current_period_start timestamptz,
  current_period_end timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index subscriptions_owner_id_idx on public.subscriptions(owner_id);
create index subscriptions_business_id_idx on public.subscriptions(business_id);

create table public.payments (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete restrict,
  business_id uuid references public.businesses(id) on delete set null,
  subscription_id uuid references public.subscriptions(id) on delete set null,
  plan_id uuid references public.plans(id) on delete set null,
  provider text not null default 'mercadopago',
  provider_payment_id text unique,
  amount_clp bigint not null check (amount_clp >= 0),
  currency char(3) not null default 'CLP' check (currency = 'CLP'),
  status public.payment_status not null default 'pending',
  paid_at timestamptz,
  created_at timestamptz not null default now()
);

create index payments_owner_created_idx on public.payments(owner_id, created_at desc);
create index payments_business_created_idx on public.payments(business_id, created_at desc);

create table public.site_settings (
  key text primary key,
  value jsonb not null,
  updated_by uuid references auth.users(id) on delete set null,
  updated_at timestamptz not null default now()
);

create or replace function public.has_role(_user_id uuid, _role public.app_role)
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (
    select 1
    from public.user_roles
    where user_id = _user_id and role = _role
  );
$$;

create or replace function public.is_admin()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select public.has_role(auth.uid(), 'admin'::public.app_role);
$$;

create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create or replace function public.handle_new_auth_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.profiles (id, full_name)
  values (
    new.id,
    coalesce(new.raw_user_meta_data ->> 'full_name', new.raw_user_meta_data ->> 'name', '')
  );

  insert into public.user_roles (user_id, role)
  values (new.id, 'customer'::public.app_role);

  return new;
end;
$$;

create or replace function public.guard_business_admin_fields()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  if auth.uid() is not null and not public.is_admin() then
    if new.owner_id is distinct from old.owner_id
      or new.status is distinct from old.status
      or new.published_at is distinct from old.published_at then
      raise exception 'Only an administrator can change business ownership or publication status';
    end if;
  end if;
  return new;
end;
$$;

create or replace function public.validate_site_setting()
returns trigger
language plpgsql
set search_path = public
as $$
declare
  lat numeric;
  lng numeric;
  zoom_level integer;
begin
  if new.key = 'map_reference' then
    if coalesce(jsonb_typeof(new.value -> 'latitude'), '') <> 'number'
      or coalesce(jsonb_typeof(new.value -> 'longitude'), '') <> 'number'
      or coalesce(jsonb_typeof(new.value -> 'zoom'), '') <> 'number' then
      raise exception 'map_reference requires numeric latitude, longitude and zoom';
    end if;

    lat := (new.value ->> 'latitude')::numeric;
    lng := (new.value ->> 'longitude')::numeric;
    zoom_level := (new.value ->> 'zoom')::integer;

    if lat not between -90 and 90 or lng not between -180 and 180 or zoom_level not between 3 and 21 then
      raise exception 'map_reference coordinates or zoom are outside valid ranges';
    end if;

    if coalesce(new.value ->> 'map_type', '') not in ('satellite', 'roadmap', 'hybrid', 'terrain') then
      raise exception 'map_reference has an unsupported map_type';
    end if;
  end if;

  new.updated_at = now();
  return new;
end;
$$;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_auth_user();

create trigger profiles_updated_at before update on public.profiles
  for each row execute procedure public.set_updated_at();
create trigger categories_updated_at before update on public.categories
  for each row execute procedure public.set_updated_at();
create trigger plans_updated_at before update on public.plans
  for each row execute procedure public.set_updated_at();
create trigger businesses_updated_at before update on public.businesses
  for each row execute procedure public.set_updated_at();
create trigger businesses_guard_admin_fields before update on public.businesses
  for each row execute procedure public.guard_business_admin_fields();
create trigger subscriptions_updated_at before update on public.subscriptions
  for each row execute procedure public.set_updated_at();
create trigger site_settings_validate before insert or update on public.site_settings
  for each row execute procedure public.validate_site_setting();

alter table public.profiles enable row level security;
alter table public.user_roles enable row level security;
alter table public.categories enable row level security;
alter table public.plans enable row level security;
alter table public.businesses enable row level security;
alter table public.business_customers enable row level security;
alter table public.business_reviews enable row level security;
alter table public.subscriptions enable row level security;
alter table public.payments enable row level security;
alter table public.site_settings enable row level security;

create policy "Profiles are visible to their owner and admins"
  on public.profiles for select to authenticated
  using (id = auth.uid() or public.is_admin());
create policy "Users update only their own profile"
  on public.profiles for update to authenticated
  using (id = auth.uid())
  with check (id = auth.uid());
create policy "Admins manage profiles"
  on public.profiles for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy "Users read their own roles"
  on public.user_roles for select to authenticated
  using (user_id = auth.uid() or public.is_admin());
create policy "Admins manage user roles"
  on public.user_roles for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy "Public reads active categories"
  on public.categories for select to anon, authenticated
  using (is_active or public.is_admin());
create policy "Admins manage categories"
  on public.categories for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy "Public reads active plans"
  on public.plans for select to anon, authenticated
  using (is_active or public.is_admin());
create policy "Admins manage plans"
  on public.plans for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy "Public reads published businesses"
  on public.businesses for select to anon, authenticated
  using (status = 'active' or owner_id = auth.uid() or public.is_admin());
create policy "Publishers create draft businesses for themselves"
  on public.businesses for insert to authenticated
  with check (
    owner_id = auth.uid()
    and status = 'draft'
    and public.has_role(auth.uid(), 'publisher'::public.app_role)
  );
create policy "Publishers update their own businesses"
  on public.businesses for update to authenticated
  using (owner_id = auth.uid() and public.has_role(auth.uid(), 'publisher'::public.app_role))
  with check (owner_id = auth.uid() and public.has_role(auth.uid(), 'publisher'::public.app_role));
create policy "Admins manage businesses"
  on public.businesses for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy "Customers and business owners read their own leads"
  on public.business_customers for select to authenticated
  using (
    customer_id = auth.uid()
    or exists (
      select 1 from public.businesses b
      where b.id = business_id and b.owner_id = auth.uid()
    )
    or public.is_admin()
  );
create policy "Customers create leads as themselves"
  on public.business_customers for insert to authenticated
  with check (customer_id = auth.uid());
create policy "Admins manage customer leads"
  on public.business_customers for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy "Public reads published reviews"
  on public.business_reviews for select to anon, authenticated
  using (is_published or customer_id = auth.uid() or public.is_admin());
create policy "Customers create their own pending reviews"
  on public.business_reviews for insert to authenticated
  with check (customer_id = auth.uid() and is_published = false);
create policy "Admins moderate reviews"
  on public.business_reviews for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy "Owners and admins read subscriptions"
  on public.subscriptions for select to authenticated
  using (owner_id = auth.uid() or public.is_admin());
create policy "Admins manage subscriptions"
  on public.subscriptions for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy "Owners and admins read payments"
  on public.payments for select to authenticated
  using (owner_id = auth.uid() or public.is_admin());
create policy "Admins manage payments"
  on public.payments for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

create policy "Everyone reads public site settings"
  on public.site_settings for select to anon, authenticated
  using (key = 'map_reference' or public.is_admin());
create policy "Admins manage site settings"
  on public.site_settings for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());

insert into public.categories (slug, name, eyebrow, image_url, sort_order)
values
  ('comida', 'Comida & café', 'PARA DISFRUTAR', 'https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=800&q=80', 1),
  ('moda', 'Moda local', 'DISEÑO CON IDENTIDAD', 'https://images.unsplash.com/photo-1445205170230-053b83016050?auto=format&fit=crop&w=800&q=80', 2),
  ('bienestar', 'Bienestar', 'CUIDADO CERCANO', 'https://images.unsplash.com/photo-1607619056574-7b8d3ee536b2?auto=format&fit=crop&w=800&q=80', 3),
  ('panaderia', 'Panadería', 'RECIÉN HECHO', 'https://images.unsplash.com/photo-1509440159596-0249088772ff?auto=format&fit=crop&w=800&q=80', 4)
on conflict (slug) do nothing;

insert into public.plans (slug, name, description, amount_clp, billing_period, is_featured, features)
values
  ('esencial', 'Esencial', 'Ficha comercial, galería y contacto directo', 4990, 'month', false, '["Ficha comercial", "Galería", "WhatsApp"]'::jsonb),
  ('destacado', 'Destacado', 'Más visibilidad y banner promocional', 9990, 'month', true, '["Ficha destacada", "Galería ampliada", "Banner promocional"]'::jsonb)
on conflict (slug) do nothing;

insert into public.site_settings (key, value)
values (
  'map_reference',
  '{"latitude": -36.14151216020107, "longitude": -71.82224037559277, "zoom": 17, "map_type": "satellite"}'::jsonb
)
on conflict (key) do nothing;

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'business-media',
  'business-media',
  true,
  10485760,
  array['image/jpeg', 'image/png', 'image/webp']
)
on conflict (id) do nothing;

create policy "Public reads business media"
  on storage.objects for select to anon, authenticated
  using (bucket_id = 'business-media');
create policy "Publishers upload media into their own folder"
  on storage.objects for insert to authenticated
  with check (
    bucket_id = 'business-media'
    and (storage.foldername(name))[1] = auth.uid()::text
    and public.has_role(auth.uid(), 'publisher'::public.app_role)
  );
create policy "Publishers update their own media"
  on storage.objects for update to authenticated
  using (
    bucket_id = 'business-media'
    and (storage.foldername(name))[1] = auth.uid()::text
    and public.has_role(auth.uid(), 'publisher'::public.app_role)
  )
  with check (
    bucket_id = 'business-media'
    and (storage.foldername(name))[1] = auth.uid()::text
    and public.has_role(auth.uid(), 'publisher'::public.app_role)
  );
create policy "Publishers delete their own media"
  on storage.objects for delete to authenticated
  using (
    bucket_id = 'business-media'
    and (storage.foldername(name))[1] = auth.uid()::text
    and public.has_role(auth.uid(), 'publisher'::public.app_role)
  );
create policy "Admins manage business media"
  on storage.objects for all to authenticated
  using (public.is_admin())
  with check (public.is_admin());
