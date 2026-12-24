const env = import.meta.env ?? {};
const supabaseUrl = env.VITE_SUPABASE_URL;
const supabaseKey = env.VITE_SUPABASE_ANON_KEY;
const hasPartialConfig = Boolean(supabaseUrl) !== Boolean(supabaseKey);
let clientPromise;

export const isSupabaseConfigured = Boolean(supabaseUrl && supabaseKey);
export const googleMapsApiKey = env.VITE_GOOGLE_MAPS_API_KEY ?? "";

export async function getSupabaseClient() {
  if (hasPartialConfig) {
    throw new Error("Configura VITE_SUPABASE_URL y VITE_SUPABASE_ANON_KEY en .env.local.");
  }
  if (!isSupabaseConfigured) return null;

  if (!clientPromise) {
    clientPromise = import("@supabase/supabase-js").then(({ createClient }) =>
      createClient(supabaseUrl, supabaseKey, {
        auth: {
          autoRefreshToken: true,
          persistSession: true,
          detectSessionInUrl: true
        }
      })
    );
  }

  return clientPromise;
}

function mapBusinessRecord(business, category) {
  const photos = [
    business.cover_image_url,
    ...(business.gallery_urls ?? [])
  ].filter(Boolean);
  const ratings = (business.business_reviews ?? []).map((review) => review.rating);
  const rating = ratings.length
    ? ratings.reduce((total, current) => total + current, 0) / ratings.length
    : 0;

  return {
    id: business.id,
    name: business.name,
    categoryId: category.slug,
    category: category.name.toLocaleUpperCase("es-CL"),
    description: business.description,
    address: business.address,
    phone: business.whatsapp_phone || business.phone,
    whatsappMessage: business.whatsapp_message,
    coordinates: [business.longitude, business.latitude],
    rating,
    reviewCount: ratings.length,
    color: business.brand_color,
    promotion: business.promotion,
    promotions: business.promotion ? [business.promotion] : [],
    photos,
    socials: business.social_links ?? {}
  };
}

export async function loadPortalData(demoData) {
  const client = await getSupabaseClient();
  if (!client) return { ...demoData, isDemo: true };

  const [categoryResult, businessResult, mapResult] = await Promise.all([
    client
      .from("categories")
      .select("id, slug, name, eyebrow, image_url, sort_order")
      .eq("is_active", true)
      .order("sort_order"),
    client
      .from("businesses")
      .select("id, category_id, name, slug, description, promotion, address, phone, whatsapp_phone, whatsapp_message, latitude, longitude, brand_color, cover_image_url, gallery_urls, social_links, business_reviews(rating)")
      .eq("status", "active")
      .order("name"),
    client
      .from("site_settings")
      .select("value")
      .eq("key", "map_reference")
      .single()
  ]);

  if (categoryResult.error) throw categoryResult.error;
  if (businessResult.error) throw businessResult.error;
  if (mapResult.error) throw mapResult.error;

  const categoryById = new Map(categoryResult.data.map((category) => [category.id, category]));
  const categories = categoryResult.data.map((category) => ({
    id: category.slug,
    name: category.name,
    eyebrow: category.eyebrow,
    image: category.image_url
  }));
  const shops = businessResult.data
    .map((business) => {
      const category = categoryById.get(business.category_id);
      return category ? mapBusinessRecord(business, category) : null;
    })
    .filter(Boolean);
  const mapReference = mapResult.data.value;

  if (
    !Number.isFinite(mapReference.latitude)
    || mapReference.latitude < -90
    || mapReference.latitude > 90
    || !Number.isFinite(mapReference.longitude)
    || mapReference.longitude < -180
    || mapReference.longitude > 180
    || !Number.isFinite(mapReference.zoom)
    || mapReference.zoom < 3
    || mapReference.zoom > 21
    || !["satellite", "roadmap", "hybrid", "terrain"].includes(mapReference.map_type)
  ) {
    throw new Error("La configuración map_reference de Supabase no es válida.");
  }

  return { categories, shops, mapReference, isDemo: false };
}

export async function getCurrentUser() {
  const client = await getSupabaseClient();
  if (!client) return null;
  const { data, error } = await client.auth.getSession();
  if (error) throw error;
  return data.session?.user ?? null;
}

export async function signInWithGoogle() {
  const client = await getSupabaseClient();
  if (!client) {
    throw new Error("Configura Supabase y habilita Google OAuth para iniciar sesión.");
  }
  const { error } = await client.auth.signInWithOAuth({
    provider: "google",
    options: { redirectTo: window.location.origin }
  });
  if (error) throw error;
}

export async function userIsAdmin(userId) {
  const client = await getSupabaseClient();
  if (!client || !userId) return false;
  const { data, error } = await client
    .from("user_roles")
    .select("role")
    .eq("user_id", userId)
    .eq("role", "admin")
    .maybeSingle();
  if (error) throw error;
  return Boolean(data);
}

export async function loadAdminSummary() {
  const client = await getSupabaseClient();
  if (!client) throw new Error("Supabase no está configurado.");

  const [profiles, businesses, payments] = await Promise.all([
    client.from("profiles").select("id", { count: "exact", head: true }),
    client.from("businesses").select("id", { count: "exact", head: true }),
    client.from("payments").select("id", { count: "exact", head: true })
  ]);
  const failedQuery = [profiles, businesses, payments].find((result) => result.error);
  if (failedQuery) throw failedQuery.error;

  return {
    users: profiles.count ?? 0,
    businesses: businesses.count ?? 0,
    payments: payments.count ?? 0
  };
}

export async function saveMapReference(mapReference, userId) {
  const client = await getSupabaseClient();
  if (!client) throw new Error("Supabase no está configurado.");

  const { error } = await client
    .from("site_settings")
    .upsert({
      key: "map_reference",
      value: mapReference,
      updated_by: userId
    });
  if (error) throw error;
}
