let googleMapsApiKey = "";

async function request(path, options = {}) {
  const response = await fetch(path, {
    credentials: "same-origin",
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers
    }
  });
  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new Error(`El servidor local respondió con un formato inválido (${response.status}).`);
  }
  if (!response.ok) throw new Error(payload.error || `Error del servidor (${response.status}).`);
  return payload;
}

export async function loadLocalPortal() {
  const data = await request("/api/portal");
  googleMapsApiKey = data.googleMapsApiKey || "";
  return data;
}

export async function loadNewsFeed() {
  return request("/api/news");
}

export async function loadBusinessReviews(businessId) {
  return request(`/api/businesses/${encodeURIComponent(businessId)}/reviews`);
}

export async function submitBusinessReview(businessId, review) {
  return request(`/api/businesses/${encodeURIComponent(businessId)}/reviews`, {
    method: "POST",
    body: JSON.stringify(review)
  });
}

export async function deleteBusinessReview(businessId, reviewId) {
  return request(
    `/api/businesses/${encodeURIComponent(businessId)}/reviews/${encodeURIComponent(reviewId)}`,
    { method: "DELETE" }
  );
}

export async function getCurrentUser() {
  try {
    const data = await request("/api/session");
    return data.user;
  } catch (error) {
    if (error.message === "No hay una sesión iniciada.") return null;
    throw error;
  }
}

export async function signInWithPassword(email, password) {
  const data = await request("/api/session", {
    method: "POST",
    body: JSON.stringify({ email, password })
  });
  return data.user;
}

export async function registerPublisher(account) {
  return request("/api/register", {
    method: "POST",
    body: JSON.stringify(account)
  });
}

export async function startGoogleOAuth(mode, registrationDraft = {}) {
  return request("/api/google/oauth/start", {
    method: "POST",
    body: JSON.stringify({ mode, registration_draft: registrationDraft })
  });
}

export async function getGoogleRegistration() {
  return request("/api/google/registration");
}

export async function registerPublisherWithGoogle(account) {
  return request("/api/register/google", {
    method: "POST",
    body: JSON.stringify(account)
  });
}

export async function requestPublisherPlanRenewal(requestedPlan) {
  return request("/api/account/plan-renewal", {
    method: "POST",
    body: JSON.stringify(requestedPlan)
  });
}

export async function requestPublisherFeaturedEvent(requestedEvent) {
  return request("/api/account/featured-events", {
    method: "POST",
    body: JSON.stringify(requestedEvent)
  });
}

export async function requestPublisherSuperfeaturedBanner(banner) {
  return request("/api/account/superfeatured-banners", {
    method: "POST",
    body: JSON.stringify(banner)
  });
}

export async function uploadPublisherSuperfeaturedBanner(bannerId, file) {
  return request(`/api/account/superfeatured-banners/${encodeURIComponent(bannerId)}/upload`, {
    method: "POST",
    body: file,
    headers: { "Content-Type": file.type }
  });
}

export async function requestPublisherFeaturedPublications(businessIds) {
  return request("/api/account/featured-publications", {
    method: "POST",
    body: JSON.stringify({ business_ids: businessIds })
  });
}

export async function updatePublisherFeaturedPublications(businessIds) {
  return request("/api/account/featured-publications", {
    method: "PUT",
    body: JSON.stringify({ business_ids: businessIds })
  });
}

export async function requestPasswordReset(email) {
  return request("/api/password-reset", {
    method: "POST",
    body: JSON.stringify({ email })
  });
}

export async function completePasswordReset(token, password) {
  return request("/api/password-reset/confirm", {
    method: "POST",
    body: JSON.stringify({ token, password })
  });
}

export async function signOut() {
  await request("/api/session/logout", { method: "POST", body: "{}" });
}

export async function loadAdminSummary() {
  return request("/api/admin/summary");
}

export async function loadAdminPublications() {
  const data = await request("/api/admin/publications");
  return data.publications;
}

export async function loadAdminMotionMedia() {
  return request("/api/admin/motion-media");
}

export async function createAdminYoutubeMotionMedia(item) {
  return request("/api/admin/motion-media", {
    method: "POST",
    body: JSON.stringify(item)
  });
}

export async function uploadAdminMotionMedia(file, targetUrl = "") {
  return request("/api/admin/motion-media/upload", {
    method: "POST",
    body: file,
    headers: {
      "Content-Type": file.type,
      "X-Media-Title": encodeURIComponent(file.name.slice(0, 120)),
      "X-Media-Target-URL": encodeURIComponent(targetUrl)
    }
  });
}

export async function deleteAdminMotionMedia(itemId) {
  return request(`/api/admin/motion-media/${encodeURIComponent(itemId)}`, {
    method: "DELETE"
  });
}

export async function createAdminPublication(publication) {
  const data = await request("/api/admin/publications", {
    method: "POST",
    body: JSON.stringify(publication)
  });
  return data.publication;
}

export async function uploadBusinessImage(image) {
  const data = await request("/api/admin/business-images", {
    method: "POST",
    body: image,
    headers: { "Content-Type": image.type }
  });
  return data.image_url;
}

export async function uploadBusinessCoverImage(image) {
  const data = await request("/api/admin/business-cover-images", {
    method: "POST",
    body: image,
    headers: { "Content-Type": image.type }
  });
  return data.image_url;
}

export async function uploadPublisherBusinessImage(image) {
  const data = await request("/api/account/business-images", {
    method: "POST",
    body: image,
    headers: { "Content-Type": image.type }
  });
  return data.image_url;
}

export async function uploadPublisherBusinessCoverImage(image) {
  const data = await request("/api/account/business-cover-images", {
    method: "POST",
    body: image,
    headers: { "Content-Type": image.type }
  });
  return data.image_url;
}

export async function uploadStoryImage(image) {
  const data = await request("/api/stories/images", {
    method: "POST",
    body: image,
    headers: { "Content-Type": image.type }
  });
  return data.media_url;
}

export async function createStory(story) {
  return request("/api/stories", {
    method: "POST",
    body: JSON.stringify(story)
  });
}

export async function deleteBusinessStory(storyId) {
  return request(`/api/stories/${encodeURIComponent(storyId)}`, {
    method: "DELETE"
  });
}

export async function loadBusinessStories(businessId) {
  return request(`/api/stories/${encodeURIComponent(businessId)}`);
}

export async function loadPublisherAccount() {
  return request("/api/account");
}

export async function updatePublisherAccount(profile) {
  return request("/api/account", {
    method: "PUT",
    body: JSON.stringify(profile)
  });
}

export async function createPublisherPublication(publication) {
  const data = await request("/api/account/publications", {
    method: "POST",
    body: JSON.stringify(publication)
  });
  return data.publication;
}

export async function updatePublisherPublication(publicationId, publication) {
  return request(`/api/account/publications/${encodeURIComponent(publicationId)}`, {
    method: "PUT",
    body: JSON.stringify(publication)
  });
}

export async function loadAdminClients() {
  return request("/api/admin/clients");
}

export async function createAdminClient(client) {
  const data = await request("/api/admin/clients", {
    method: "POST",
    body: JSON.stringify(client)
  });
  return data.client;
}

export async function updateAdminClient(clientId, client) {
  return request(`/api/admin/clients/${encodeURIComponent(clientId)}`, {
    method: "PUT",
    body: JSON.stringify(client)
  });
}

export async function recordAdminClientPayment(clientId, payment) {
  return request(`/api/admin/clients/${encodeURIComponent(clientId)}/payments`, {
    method: "POST",
    body: JSON.stringify(payment)
  });
}

export async function deleteAdminClient(clientId) {
  return request(`/api/admin/clients/${encodeURIComponent(clientId)}`, { method: "DELETE" });
}

export async function loadAdminPayments() {
  const data = await request("/api/admin/payments");
  return data.payments;
}

export async function loadAdminPricing() {
  return request("/api/admin/pricing");
}

export async function updateAdminPricing(pricingSettings) {
  return request("/api/admin/pricing", {
    method: "PUT",
    body: JSON.stringify(pricingSettings)
  });
}

export async function loadAdminFeaturedEvents() {
  return request("/api/admin/featured-events");
}

export async function loadAdminSuperfeaturedBanners() {
  return request("/api/admin/superfeatured-banners");
}

export async function loadAdminSitePopups() {
  return request("/api/admin/site-popups");
}

export async function uploadAdminSitePopup(file, title) {
  return request("/api/admin/site-popups", {
    method: "POST",
    body: file,
    headers: {
      "Content-Type": file.type,
      "X-Popup-Title": encodeURIComponent(title)
    }
  });
}

export async function deleteAdminSitePopup(popupId) {
  return request(`/api/admin/site-popups/${encodeURIComponent(popupId)}`, {
    method: "DELETE"
  });
}

export async function createAdminSuperfeaturedBanner(banner) {
  return request("/api/admin/superfeatured-banners", {
    method: "POST",
    body: JSON.stringify(banner)
  });
}

export async function confirmAdminSuperfeaturedBanner(bannerId, payment) {
  return request(`/api/admin/superfeatured-banners/${encodeURIComponent(bannerId)}/confirm`, {
    method: "POST",
    body: JSON.stringify(payment)
  });
}

export async function uploadAdminSuperfeaturedBanner(bannerId, file) {
  return request(`/api/admin/superfeatured-banners/${encodeURIComponent(bannerId)}/upload`, {
    method: "POST",
    body: file,
    headers: { "Content-Type": file.type }
  });
}

export async function approveAdminSuperfeaturedBanner(bannerId) {
  return request(`/api/admin/superfeatured-banners/${encodeURIComponent(bannerId)}/approve`, {
    method: "POST",
    body: JSON.stringify({})
  });
}

export async function confirmAdminFeaturedEvent(eventId, payment) {
  return request(`/api/admin/featured-events/${encodeURIComponent(eventId)}/confirm`, {
    method: "POST",
    body: JSON.stringify(payment)
  });
}

export async function loadAdminFeaturedPublications() {
  return request("/api/admin/featured-publications");
}

export async function confirmAdminFeaturedPublications(requestId, payment) {
  return request(`/api/admin/featured-publications/${encodeURIComponent(requestId)}/confirm`, {
    method: "POST",
    body: JSON.stringify(payment)
  });
}

export async function loadAdminEventFlash() {
  return request("/api/admin/event-flash");
}

export async function createAdminEventFlash(post) {
  return request("/api/admin/event-flash", {
    method: "POST",
    body: JSON.stringify(post)
  });
}

export async function deleteAdminEventFlash(postId) {
  return request(`/api/admin/event-flash/${encodeURIComponent(postId)}`, {
    method: "DELETE"
  });
}

export async function updatePublicationStatus(publicationId, status) {
  return request(`/api/admin/publications/${encodeURIComponent(publicationId)}`, {
    method: "PUT",
    body: JSON.stringify({ status })
  });
}

export async function updateAdminPublicationFeatured(publicationId, featured) {
  return request(`/api/admin/publications/${encodeURIComponent(publicationId)}`, {
    method: "PUT",
    body: JSON.stringify({ featured_by_admin: featured })
  });
}

export async function updateAdminPublication(publicationId, publication) {
  return request(`/api/admin/publications/${encodeURIComponent(publicationId)}`, {
    method: "PUT",
    body: JSON.stringify(publication)
  });
}

export async function deleteAdminPublication(publicationId) {
  return request(`/api/admin/publications/${encodeURIComponent(publicationId)}`, { method: "DELETE" });
}

export async function deletePublisherPublication(publicationId) {
  return request(`/api/account/publications/${encodeURIComponent(publicationId)}`, { method: "DELETE" });
}

export async function createCategory(category) {
  const data = await request("/api/admin/categories", {
    method: "POST",
    body: JSON.stringify(category)
  });
  return data.category;
}

export async function uploadCategoryImage(image) {
  const data = await request("/api/admin/category-images", {
    method: "POST",
    body: image,
    headers: { "Content-Type": image.type }
  });
  return data.image_url;
}

export async function saveMapReference(mapReference) {
  const data = await request("/api/admin/map", {
    method: "PUT",
    body: JSON.stringify(mapReference)
  });
  return data.mapReference;
}

export function getGoogleMapsApiKey() {
  return googleMapsApiKey;
}
