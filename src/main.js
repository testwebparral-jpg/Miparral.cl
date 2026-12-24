import {
  createAdminClient,
  createAdminPublication,
  createAdminSuperfeaturedBanner,
  deleteAdminSitePopup,
  createStory,
  createPublisherPublication,
  createCategory,
  deleteAdminClient,
  deleteAdminPublication,
  deleteBusinessStory,
  deleteBusinessReview,
  deletePublisherPublication,
  getCurrentUser,
  getGoogleRegistration,
  completePasswordReset,
  loadAdminClients,
  loadAdminPricing,
  loadAdminSuperfeaturedBanners,
  loadAdminSitePopups,
  loadAdminFeaturedPublications,
  loadAdminPayments,
  loadAdminPublications,
  loadAdminMotionMedia,
  loadAdminSummary,
  loadNewsFeed,
  loadBusinessReviews,
  loadBusinessStories,
  loadPublisherAccount,
  loadLocalPortal,
  recordAdminClientPayment,
  requestPasswordReset,
  registerPublisher,
  registerPublisherWithGoogle,
  requestPublisherPlanRenewal,
  requestPublisherSuperfeaturedBanner,
  updateAdminPricing,
  approveAdminSuperfeaturedBanner,
  confirmAdminSuperfeaturedBanner,
  confirmAdminFeaturedPublications,
  createAdminYoutubeMotionMedia,
  deleteAdminMotionMedia,
  saveMapReference,
  signInWithPassword,
  startGoogleOAuth,
  signOut,
  submitBusinessReview,
  updateAdminClient,
  updateAdminPublicationFeatured,
  updateAdminPublication,
  updatePublisherAccount,
  updatePublisherFeaturedPublications,
  requestPublisherFeaturedPublications,
  updatePublisherPublication,
  uploadBusinessImage,
  uploadBusinessCoverImage,
  uploadStoryImage,
  uploadPublisherBusinessCoverImage,
  uploadPublisherBusinessImage,
  uploadCategoryImage,
  uploadAdminMotionMedia,
  uploadAdminSitePopup,
  uploadAdminSuperfeaturedBanner,
  uploadPublisherSuperfeaturedBanner,
  updatePublicationStatus
} from "./data/localApi.js";
import { loadGoogleMapsApi } from "./data/googleMaps.js";
import { loadLeaflet } from "./data/leafletMap.js";

let portalData;
try {
  portalData = await loadLocalPortal();
} catch (error) {
  const message = document.createElement("section");
  message.className = "startup-error";
  const heading = document.createElement("h1");
  heading.textContent = "No se pudo conectar con la base de datos local.";
  const details = document.createElement("p");
  details.textContent = `${error.message} Inicia el servidor con: py server.py`;
  message.append(heading, details);
  document.querySelector("#app").replaceChildren(message);
  throw error;
}
const PASSWORD_MIN_LENGTH = 12;
const PASSWORD_MAX_LENGTH = 128;
let { categories, shops, mapReference } = portalData;
let featuredShops = portalData.featuredShops;
let eventFlashPosts = portalData.eventFlashPosts || [];
let motionMedia = portalData.motionMedia || [];
let motionMediaLayerIndex = 0;
let superfeaturedBanners = portalData.superfeaturedBanners || [];
let sitePopups = portalData.sitePopups || [];
let availablePlans = portalData.plans || [];
let siteMode = portalData.siteMode || "paid";
let featuredPricePerPublication = portalData.featuredPricePerPublication || 0;
let superfeaturedBannerDailyPrice = portalData.superfeaturedBannerDailyPrice || 0;
let homeMapReference = { ...mapReference };

const categoryCarousel = document.querySelector("#category-carousel");
const featuredCarousel = document.querySelector("#featured-carousel");
const featuredDock = document.querySelector("#featured-dock");
const newsDock = document.querySelector("#news-dock");
const newsCarousel = document.querySelector("#news-carousel");
const newsStatus = document.querySelector("#news-status");
const newsDialog = document.querySelector("#news-dialog");
const newsDialogContent = document.querySelector("#news-dialog-content");
const sitePopupDialog = document.querySelector("#site-popup-dialog");
const sitePopupContent = document.querySelector("#site-popup-content");
const termsDialog = document.querySelector("#terms-dialog");
const termsInfoButton = document.querySelector(".site-footer-info");
const explorePanel = document.querySelector("#explore-panel");
const mapFrame = document.querySelector("#full-map");
const mapCategoryFilter = document.querySelector("#map-category-filter");
const cityInfo = document.querySelector(".city-info");
const parralDateTime = document.querySelector("#parral-date-time");
const weatherIcon = document.querySelector("#weather-icon");
const weatherValue = document.querySelector("#weather-value");
const searchForm = document.querySelector("#search-form");
const searchInput = document.querySelector("#search-input");
const searchSuggestions = document.querySelector("#search-suggestions");
const topbar = document.querySelector(".topbar");
const topActions = document.querySelector(".top-actions");
const topbarSessionUser = document.querySelector("#topbar-session-user");
const topbarSessionName = document.querySelector("#topbar-session-name");
const dialog = document.querySelector("#account-dialog");
const dialogContent = document.querySelector("#dialog-content");
const storyViewerDialog = document.querySelector("#story-viewer-dialog");
const storyViewerContent = document.querySelector("#story-viewer-content");
const toast = document.querySelector("#toast");
const app = document.querySelector("#app");
const SATELLITE_TILE_URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}";
const TERRAIN_TILE_URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}";
let adminSummary = null;
let currentUser = null;
let adminPublicationEditId = "";
let clientPublicationEditId = "";
let clientPublicationFormOpen = false;
let clientAccount = null;
let mainLeafletMap = null;
let mainMapLayers = null;
let activeMainMapLayer = null;
let shopLocationMap = null;
const businessMarkers = new Map();
const mapOnlyCategoryIds = new Set();
let mapCategoryFilterDrag = null;
let publicationLocationMap = null;
let publicationLocationMarker = null;
let adminMapReferenceMap = null;
let adminMapReferenceMarker = null;
let publicationOwnerPrefill = "";
let publicationPhotos = [];
let publicationCoverPreviewUrl = "";
let publicationLogoPreviewUrl = "";
let publicationProfileCrop = { zoom: 1, horizontal: 50, vertical: 50 };
let storyViewer = null;
let storyViewerTimer = 0;
let storyImagePreviewUrl = "";
let newsItems = [];
let sitePopupIndex = 0;
let sitePopupTimer = 0;
let mascotSequenceTimer = 0;
let mascotIdleTimer = 0;
let mascotSequenceId = 0;
let mascotDragState = null;
let mascotGradientSequence = 0;
let mascotFactErrorShownAt = 0;
let mascotFactHideTimer = 0;
let mascotDismissed = false;
let mascotRestoreButton = null;
let mascotGreetingHideTimer = 0;
let mascotGreetingRemoveTimer = 0;
let activePortalHint = null;
let portalHintHideTimer = 0;
let portalHintPositionFrame = 0;
let adminCreateMode = {
  categories: false,
  publications: false,
  clients: false
};

const MASCOT_FACT_DISPLAY_MS = 10_000;
const MASCOT_FACT_INTERVAL_MS = 120_000;
const MASCOT_FACT_MAX_LENGTH = 220;
const MASCOT_VISIBILITY_STORAGE_KEY = "ciudad-mascot-hidden";
const MASCOT_GREETING_DISPLAY_MS = 4_500;
const MASCOT_FACTS = [
  "Su nombre viene de las parras: en la época colonial el sector era conocido por la abundancia de parras, lo que terminó bautizando a la ciudad.",
  "Antes de las estancias coloniales y la villa española, el territorio ya estaba habitado por comunidades picunches.",
  "La primera parroquia nació en 1771: el obispo de Concepción creó la doctrina de Parral el 7 de enero de 1771.",
  "El busto de Ambrosio O'Higgins se fundió con llaves: en 1943 las familias parralinas reunieron 300 kilos de bronce con llaves, candados y cañerías.",
  "Las Termas de Catillo fueron descubiertas en 1730 según la tradición de un religioso franciscano.",
  "Ambrosio O'Higgins se desviaba de su ruta para visitar las Termas de Catillo en sus viajes entre Chillán y Parral.",
  "Las aguas de Catillo se estudiaron médicamente en 1929 por el doctor Moisés Amaral.",
  "El puente ferroviario Perquilauquén mide 135 metros, fue inaugurado en marzo de 1896 y fue diseñado por Máximo Dorlhiac Merlet.",
  "Las vigas metálicas del puente Perquilauquén se fabricaron en maestranzas de Valparaíso.",
  "El puente Perquilauquén es Monumento Histórico desde el año 2000.",
  "Al ramal Parral-Cauquenes lo llamaban el «Tren del Oeste».",
  "El Barrio Estación instaló una locomotora como monumento en 2020.",
  "La madre de Pablo Neruda, Rosa Basoalto, descansa en el Cementerio Parroquial San José de Parral.",
  "La plazoleta Pablo Neruda frente a la estación fue inaugurada en 2004.",
  "Parral aporta cerca del 60 % del arroz de Chile.",
  "El cultivo masivo de arroz en Parral despegó en los años 60 con la construcción del Embalse Digua.",
  "En la zona precordillerana de Parral existen petroglifos atribuidos a antiguos grupos cazadores-recolectores.",
  "Una rama de la familia de Juan Ibáñez Evans, fundador de Parral, descendió al presidente Carlos Ibáñez del Campo.",
  "El río Perquilauquén marca el límite natural entre las regiones de Maule y Ñuble.",
  "Parral conserva una fuerte tradición de canto a lo humano y lo divino."
];

let lastMascotFactIndex = -1;

const state = {
  categoryId: null,
  shopId: null,
  photoIndex: 0,
  lightboxPointerStartX: null,
  dragging: false
};

const escapeHtml = (value) =>
  String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[character]);

const normalizeSearch = (value) =>
  String(value)
    .toLocaleLowerCase("es-CL")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim();

const localUploadPrefixes = [
  "/uploads/categories/",
  "/uploads/businesses/",
  "/uploads/stories/",
  "/uploads/motion/",
  "/uploads/site-popups/"
];

const safeUrl = (value) => {
  try {
    if (
      typeof value === "string"
      && localUploadPrefixes.some((prefix) => value.startsWith(prefix))
    ) {
      const url = new URL(value, window.location.origin);
      return url.origin === window.location.origin
        && localUploadPrefixes.some((prefix) => url.pathname.startsWith(prefix))
        ? url.href
        : "#";
    }
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : "#";
  } catch {
    return "#";
  }
};

const safeColor = (value) => (/^#[0-9a-f]{6}$/i.test(value) ? value : "#7a9378");

function socialIcon(network) {
  if (network === "instagram") {
    return '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"></rect><circle cx="12" cy="12" r="4"></circle><circle cx="18" cy="6" r="1" class="icon-fill"></circle></svg>';
  }
  if (network === "facebook") return '<span class="facebook-icon" aria-hidden="true">f</span>';
  return '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"></circle><path d="M3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18"></path></svg>';
}

function renderPublicationProfilePreview(source) {
  const preview = document.querySelector("#publication-profile-preview");
  if (!preview) return;
  preview.innerHTML = source
    ? `<img src="${escapeHtml(source)}" alt="Vista previa de foto de perfil" /><button type="button" data-remove-publication-profile aria-label="Quitar foto de perfil">×</button>`
    : "<span>La foto aparecerá dentro del círculo del perfil.</span>";
  const image = preview.querySelector("img");
  if (image) {
    image.style.objectPosition = `${publicationProfileCrop.horizontal}% ${publicationProfileCrop.vertical}%`;
    image.style.transform = `scale(${publicationProfileCrop.zoom})`;
  }
}

function getMapTypeId(reference, maps) {
  return {
    satellite: maps.MapTypeId.SATELLITE,
    hybrid: maps.MapTypeId.HYBRID,
    roadmap: maps.MapTypeId.ROADMAP,
    terrain: maps.MapTypeId.TERRAIN
  }[reference.map_type] ?? maps.MapTypeId.SATELLITE;
}

function getPlatformMarkerIcon(maps) {
  return {
    path: "M 12 1 L 15.2 8 L 23 9 L 17.3 14.4 L 18.7 22 L 12 18.3 L 5.3 22 L 6.7 14.4 L 1 9 L 8.8 8 Z",
    fillColor: "#e5ad3c",
    fillOpacity: 1,
    strokeColor: "#fffefa",
    strokeWeight: 2,
    scale: 1.25,
    anchor: new maps.Point(12, 12)
  };
}

function renderMascotCharacter() {
  const gradientSequence = ++mascotGradientSequence;
  const bodyGradientId = `mascot-body-gradient-${gradientSequence}`;
  const shineGradientId = `mascot-shine-gradient-${gradientSequence}`;
  return `
    <div class="mascot-character" data-mascot-character data-pose="stand" data-action="idle" role="img" aria-label="Personaje de MiParral.cl con sombrero blanco; saluda, gira, pestañea y muestra una espiga de arroz. Puedes arrastrarme por la pantalla.">
      <div class="mascot-figure">
        <span class="mascot-shadow"></span>
        <div class="mascot-legs">
          <span class="mascot-leg mascot-leg-left"><i class="mascot-shoe"></i></span>
          <span class="mascot-leg mascot-leg-right"><i class="mascot-shoe"></i></span>
        </div>
        <div class="mascot-arm mascot-arm-left"><i class="mascot-hand"></i></div>
        <div class="mascot-arm mascot-arm-right"><i class="mascot-hand"></i></div>
        <span class="mascot-hat" aria-hidden="true"><i></i></span>
        <svg class="mascot-map-pin" viewBox="0 0 120 148" aria-hidden="true" focusable="false">
          <defs>
            <linearGradient id="${bodyGradientId}" x1="0" y1="0" x2="0.8" y2="1">
              <stop offset="0" stop-color="#62b7ff" />
              <stop offset="0.38" stop-color="#1672ff" />
              <stop offset="0.76" stop-color="#0755ed" />
              <stop offset="1" stop-color="#0736a7" />
            </linearGradient>
            <linearGradient id="${shineGradientId}" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stop-color="#fff" stop-opacity="0.78" />
              <stop offset="1" stop-color="#fff" stop-opacity="0" />
            </linearGradient>
          </defs>
          <path class="mascot-map-pin-body" style="fill:url(#${bodyGradientId})" stroke="#063da9" stroke-width="2.5" d="M60 4C29.1 4 4 29.1 4 60c0 34.2 38.3 77.3 51.8 91.3a5.8 5.8 0 0 0 8.4 0C77.7 137.3 116 94.2 116 60 116 29.1 90.9 4 60 4Z" />
          <path class="mascot-map-pin-gloss" style="fill:url(#${shineGradientId})" d="M19 48c4-17 18-29 36-32-14 8-23 23-25 41-2 17 4 34 15 49C24 91 14 69 19 48Z" />
        </svg>
        <span class="mascot-eyebrows" aria-hidden="true"><i></i><i></i></span>
        <span class="mascot-eyes"><i></i><i></i></span>
        <span class="mascot-cheeks"><i></i><i></i></span>
        <i class="mascot-mouth"></i>
        <img class="mascot-chest-logo" src="/logo.png" alt="" aria-hidden="true" />
        <span class="mascot-pocket" aria-hidden="true"></span>
        <svg class="mascot-rice-stalk" viewBox="0 0 32 56" aria-hidden="true" focusable="false">
          <path class="mascot-rice-stem" d="M8 54C12 41 16 28 20 8" />
          <path class="mascot-rice-leaf" d="M11 42C4 40 2 35 2 31c6 0 11 3 12 8M15 31c7-2 10-7 10-12-6 1-10 4-12 9" />
          <ellipse cx="22" cy="8" rx="3" ry="5" transform="rotate(18 22 8)" />
          <ellipse cx="18" cy="12" rx="3" ry="5" transform="rotate(-18 18 12)" />
          <ellipse cx="24" cy="15" rx="3" ry="5" transform="rotate(20 24 15)" />
          <ellipse cx="18" cy="19" rx="3" ry="5" transform="rotate(-18 18 19)" />
          <ellipse cx="23" cy="22" rx="3" ry="5" transform="rotate(20 23 22)" />
        </svg>
        <span class="mascot-thought">…</span>
      </div>
    </div>
  `;
}

function getMascotCharacter() {
  if (dialog.open && dialog.dataset.dialogView === "shop") {
    const dialogCharacter = dialogContent.querySelector("[data-mascot-character]");
    if (dialogCharacter) return dialogCharacter;
  }
  if (document.querySelector("#portal-mascot")?.hidden) return null;
  return document.querySelector("#portal-mascot [data-mascot-character]");
}

function setMascotPose(pose) {
  const character = getMascotCharacter();
  if (character) character.dataset.pose = pose;
}

function setMascotLocation(location) {
  const stage = document.querySelector("#portal-mascot");
  if (!stage) return;
  if (location !== "dragged" && location !== "wandering") {
    ["left", "top", "right", "bottom", "transform", "transform-origin", "transition"].forEach((property) => {
      stage.style.removeProperty(property);
    });
  }
  stage.dataset.location = location;
}

function setMascotDismissed(dismissed) {
  mascotDismissed = dismissed;
  try {
    if (dismissed) window.localStorage.setItem(MASCOT_VISIBILITY_STORAGE_KEY, "true");
    else window.localStorage.removeItem(MASCOT_VISIBILITY_STORAGE_KEY);
  } catch (error) {
    console.warn("No se pudo guardar la preferencia del personaje.", error);
    showToast("No pudimos guardar esta preferencia en el navegador.");
  }

  const stage = document.querySelector("#portal-mascot");
  const restoreButton = document.querySelector("#mascot-restore");
  if (stage) stage.hidden = dismissed;
  if (restoreButton) restoreButton.hidden = !dismissed;

  if (dismissed) {
    window.clearTimeout(mascotSequenceTimer);
    window.clearTimeout(mascotIdleTimer);
    mascotSequenceId += 1;
    hideMascotSign();
    hideMascotFact();
    showToast("Personaje oculto. Puedes volver a mostrarlo desde el botón inferior.");
    return;
  }

  setMascotLocation(state.categoryId ? "panel" : "categories");
  playMascotSequence(["wave"], () => setMascotPose("stand"));
  showToast("Personaje visible.");
}

function scheduleMascotIdle(delay = 5000 + Math.random() * 4000) {
  if (mascotDismissed || document.querySelector("#portal-mascot")?.hidden) return;
  window.clearTimeout(mascotIdleTimer);
  mascotIdleTimer = window.setTimeout(() => {
    const idleActions = ["wave", "walk", "laugh", "jump", "spin", "dance", "think", "rice"];
    const action = idleActions[Math.floor(Math.random() * idleActions.length)];
    if (dialog.open || Math.random() > 0.45) {
      playMascotSequence([action]);
      return;
    }
    moveMascotToRandomSpot(action);
  }, delay);
}

function moveMascotToRandomSpot(gesture) {
  const stage = document.querySelector("#portal-mascot");
  if (!stage || stage.hidden || mascotDragState || dialog.open) return;

  const previousRect = stage.getBoundingClientRect();
  stage.style.transition = "none";
  stage.style.transform = getComputedStyle(stage).transform;
  stage.style.transformOrigin = "top left";
  stage.dataset.location = "wandering";
  stage.style.left = `${previousRect.left}px`;
  stage.style.top = `${previousRect.top}px`;
  stage.style.right = "auto";
  stage.style.bottom = "auto";
  stage.getBoundingClientRect();

  const rect = stage.getBoundingClientRect();
  const maxLeft = Math.max(0, window.innerWidth - rect.width);
  const maxTop = Math.max(0, window.innerHeight - rect.height);
  const left = Math.random() * maxLeft;
  const top = Math.random() * maxTop;
  stage.style.transition = "left 2400ms cubic-bezier(0.2, 0.8, 0.2, 1), top 2400ms cubic-bezier(0.2, 0.8, 0.2, 1)";
  stage.style.left = `${left}px`;
  stage.style.top = `${top}px`;
  setMascotPose(state.categoryId ? "look" : "stand");
  playMascotSequence(["walk", gesture]);
}

function startMascotDrag(event) {
  if (event.button !== 0 && event.pointerType !== "touch") return;
  const character = event.target.closest("[data-mascot-character]");
  const stage = character?.closest(".mascot-stage");
  if (!character || !stage || stage.hidden) return;

  window.clearTimeout(mascotSequenceTimer);
  window.clearTimeout(mascotIdleTimer);
  mascotSequenceId += 1;
  const rect = stage.getBoundingClientRect();
  const offsetParent = stage.id === "dialog-mascot" ? stage.offsetParent : null;
  const parentRect = offsetParent?.getBoundingClientRect();
  stage.style.transition = "none";
  stage.style.transform = getComputedStyle(stage).transform;
  stage.style.transformOrigin = "top left";
  stage.dataset.location = "dragged";
  stage.style.right = "auto";
  stage.style.bottom = "auto";
  stage.style.left = `${rect.left - (parentRect?.left || 0)}px`;
  stage.style.top = `${rect.top - (parentRect?.top || 0)}px`;
  stage.getBoundingClientRect();
  mascotDragState = {
    pointerId: event.pointerId,
    character,
    stage,
    offsetParent,
    offsetX: event.clientX - rect.left,
    offsetY: event.clientY - rect.top
  };
  character.style.cursor = "grabbing";
  character.setPointerCapture(event.pointerId);
  document.body.classList.add("mascot-dragging");
  event.preventDefault();
}

function moveDraggedMascot(event) {
  if (!mascotDragState || event.pointerId !== mascotDragState.pointerId) return;
  const { stage, offsetParent, offsetX, offsetY } = mascotDragState;
  const rect = stage.getBoundingClientRect();
  const parentRect = offsetParent?.getBoundingClientRect();
  const left = offsetParent
    ? Math.max(0, Math.min(offsetParent.clientWidth - rect.width, event.clientX - offsetX - parentRect.left))
    : Math.max(0, Math.min(window.innerWidth - rect.width, event.clientX - offsetX));
  const top = offsetParent
    ? Math.max(0, Math.min(offsetParent.clientHeight - rect.height, event.clientY - offsetY - parentRect.top))
    : Math.max(0, Math.min(window.innerHeight - rect.height, event.clientY - offsetY));
  stage.style.left = `${left}px`;
  stage.style.top = `${top}px`;
}

function finishMascotDrag(event) {
  if (!mascotDragState || event.pointerId !== mascotDragState.pointerId) return;
  const { character, stage } = mascotDragState;
  if (character.hasPointerCapture(event.pointerId)) character.releasePointerCapture(event.pointerId);
  mascotDragState = null;
  character.style.removeProperty("cursor");
  document.body.classList.remove("mascot-dragging");
  const factBubble = stage.querySelector("#mascot-fact");
  if (factBubble && !factBubble.hidden) positionMascotFactBubble(stage, factBubble);
  character.dataset.pose = state.categoryId ? "look" : "stand";
  playMascotSequence(["wave"]);
}

function playMascotSequence(actions, onComplete = null) {
  window.clearTimeout(mascotSequenceTimer);
  window.clearTimeout(mascotIdleTimer);
  const sequenceId = ++mascotSequenceId;
  let actionIndex = 0;
  const durations = {
    wave: 1700,
    point: 1300,
    push: 1450,
    walk: 2400,
    jump: 900,
    bow: 1100,
    clap: 1450,
    laugh: 1300,
    spin: 1400,
    dance: 1800,
    blink: 450,
    rice: 2200,
    think: 1600,
    raise: 1200
  };
  const runNextAction = () => {
    if (sequenceId !== mascotSequenceId) return;
    const character = getMascotCharacter();
    if (!character) return;
    if (actionIndex >= actions.length) {
      character.dataset.action = "idle";
      if (onComplete) onComplete();
      scheduleMascotIdle();
      return;
    }
    const action = actions[actionIndex++];
    character.dataset.action = action;
    mascotSequenceTimer = window.setTimeout(runNextAction, durations[action] || 1200);
  };
  runNextAction();
}

function hideMascotSign() {
  const sign = document.querySelector("#mascot-sign");
  if (!sign) return;
  sign.hidden = true;
  window.clearTimeout(Number(sign.dataset.hideTimer));
  sign.dataset.hideTimer = "";
}

function hideMascotFact() {
  window.clearTimeout(mascotFactHideTimer);
  mascotFactHideTimer = 0;
  const bubble = document.querySelector("#mascot-fact");
  if (bubble) bubble.hidden = true;
  const stage = document.querySelector("#portal-mascot");
  if (stage) stage.dataset.factVisible = "false";
}

function performMascotAfterFact() {
  const stage = document.querySelector("#portal-mascot");
  const sign = document.querySelector("#mascot-sign");
  if (
    !stage
    || stage.hidden
    || mascotDragState
    || dialog.open
    || !sign?.hidden
  ) {
    return;
  }

  const gestures = ["spin", "clap", "laugh", "blink", "rice"];
  const gesture = gestures[Math.floor(Math.random() * gestures.length)];
  if (Math.random() < 0.45) moveMascotToRandomSpot(gesture);
  else playMascotSequence([gesture]);
}

function positionMascotFactBubble(stage, bubble) {
  const stageRect = stage.getBoundingClientRect();
  const scale = stage.offsetWidth ? stageRect.width / stage.offsetWidth : 1;
  const bubbleOnRight = stageRect.left + stageRect.width / 2 <= window.innerWidth / 2;
  const availableWidth = bubbleOnRight
    ? (window.innerWidth - stageRect.left - 12) / scale
    : (stageRect.right - 12) / scale;

  bubble.style.width = `${Math.max(0, Math.min(280, window.innerWidth - 24, availableWidth))}px`;
  bubble.style.left = bubbleOnRight ? "0" : "auto";
  bubble.style.right = bubbleOnRight ? "auto" : "0";
  bubble.style.top = "auto";
  bubble.style.bottom = "auto";
  bubble.dataset.anchor = bubbleOnRight ? "left" : "right";
  stage.dataset.factVisible = "true";
  bubble.hidden = false;

  const bubbleRect = bubble.getBoundingClientRect();
  const character = stage.querySelector("[data-mascot-character]");
  const characterRect = character?.getBoundingClientRect() || stageRect;
  const characterTop = (characterRect.top - stageRect.top) / scale;
  const characterBottom = (characterRect.bottom - stageRect.top) / scale;
  const spaceAbove = characterRect.top - 12;
  const spaceBelow = window.innerHeight - characterRect.bottom - 12;
  if (spaceAbove >= bubbleRect.height || spaceAbove >= spaceBelow) {
    bubble.dataset.side = "above";
    bubble.style.top = "auto";
    bubble.style.bottom = `calc(100% - ${characterTop}px + 3px)`;
  } else {
    bubble.dataset.side = "below";
    bubble.style.top = `${characterBottom + 3}px`;
    bubble.style.bottom = "auto";
  }
}

async function showMascotFact() {
  const stage = document.querySelector("#portal-mascot");
  const bubble = stage?.querySelector("#mascot-fact");
  const sign = stage?.querySelector("#mascot-sign");
  if (!stage || !bubble || !sign || stage.hidden || dialog.open || !sign.hidden) return;

  hideMascotFact();
  let factIndex;
  do {
    factIndex = Math.floor(Math.random() * MASCOT_FACTS.length);
  } while (MASCOT_FACTS.length > 1 && factIndex === lastMascotFactIndex);
  lastMascotFactIndex = factIndex;

  const factText = MASCOT_FACTS[factIndex];
  const briefFactText = factText.length > MASCOT_FACT_MAX_LENGTH
    ? `${factText.slice(0, MASCOT_FACT_MAX_LENGTH - 1).trimEnd()}…`
    : factText;
  bubble.querySelector("[data-mascot-fact-text]").textContent = briefFactText;
  bubble.querySelector("[data-mascot-fact-source]").textContent = "Historia y cultura local";
  bubble.removeAttribute("href");
  bubble.removeAttribute("target");
  bubble.removeAttribute("rel");
  bubble.setAttribute("aria-label", `Dato de Parral: ${factText}`);
  positionMascotFactBubble(stage, bubble);
  mascotFactHideTimer = window.setTimeout(() => {
    hideMascotFact();
    performMascotAfterFact();
  }, MASCOT_FACT_DISPLAY_MS);
}

function showMascotSign() {
  const stage = document.querySelector("#portal-mascot");
  if (!stage || stage.hidden || mascotDismissed) return;
  const sign = document.querySelector("#mascot-sign");
  if (!sign) return;
  hideMascotFact();
  sign.hidden = false;
  playMascotSequence(["raise"]);
  sign.dataset.hideTimer = String(window.setTimeout(hideMascotSign, 11000));
}

function initializeMascot() {
  try {
    mascotDismissed = window.localStorage.getItem(MASCOT_VISIBILITY_STORAGE_KEY) === "true";
  } catch (error) {
    console.warn("No se pudo leer la preferencia del personaje.", error);
  }
  const stage = document.createElement("div");
  stage.id = "portal-mascot";
  stage.className = "mascot-stage";
  stage.dataset.location = "rest";
  stage.dataset.factVisible = "false";
  stage.innerHTML = `
    <button class="mascot-dismiss" type="button" data-action="hide-mascot" aria-label="Ocultar personaje" title="Ocultar personaje">×</button>
    <button class="mascot-sign" id="mascot-sign" type="button" data-action="register" aria-label="Publica tu comercio: crear cuenta comercial" hidden>
      <span>Publica tu comercio</span><i aria-hidden="true">↗</i>
    </button>
    <aside class="mascot-fact" id="mascot-fact" aria-label="Dato de Parral" hidden>
      <div class="mascot-fact-heading">
        <span class="mascot-fact-title"><i aria-hidden="true">✦</i><strong>¿SABÍAS QUE?</strong></span>
        <button class="mascot-fact-close" type="button" aria-label="Cerrar dato">×</button>
      </div>
      <span data-mascot-fact-text></span>
      <small>Fuente: <span data-mascot-fact-source></span></small>
    </aside>
    ${renderMascotCharacter()}
  `;
  stage.hidden = mascotDismissed;
  mascotRestoreButton = document.createElement("button");
  mascotRestoreButton.id = "mascot-restore";
  mascotRestoreButton.className = "mascot-restore";
  mascotRestoreButton.type = "button";
  mascotRestoreButton.dataset.action = "show-mascot";
  mascotRestoreButton.textContent = "Mostrar personaje";
  mascotRestoreButton.setAttribute("aria-label", "Mostrar personaje azul");
  mascotRestoreButton.hidden = !mascotDismissed;
  document.body.append(stage);
  topActions.append(mascotRestoreButton);
  stage.addEventListener("click", (event) => {
    if (!event.target.closest(".mascot-fact-close")) return;
    event.stopPropagation();
    hideMascotFact();
  });
  stage.addEventListener("transitionend", () => {
    const bubble = stage.querySelector("#mascot-fact");
    if (bubble && !bubble.hidden) positionMascotFactBubble(stage, bubble);
  });
  document.addEventListener("pointerdown", startMascotDrag);
  window.addEventListener("pointermove", moveDraggedMascot);
  window.addEventListener("pointerup", finishMascotDrag);
  window.addEventListener("pointercancel", finishMascotDrag);
  window.addEventListener("resize", () => {
    const bubble = stage.querySelector("#mascot-fact");
    if (bubble && !bubble.hidden) positionMascotFactBubble(stage, bubble);
  });
  window.setTimeout(() => {
    if (mascotDismissed) return;
    setMascotLocation("categories");
    playMascotSequence(["wave"], () => setMascotPose("stand"));
  }, 700);
  window.setTimeout(() => {
    if (!mascotDismissed) void showMascotFact();
  }, 2500);
  window.setInterval(showMascotSign, 5 * 60 * 1000);
  window.setInterval(() => { void showMascotFact(); }, MASCOT_FACT_INTERVAL_MS);
}

async function initializeMainMap() {
  try {
    const leaflet = await loadLeaflet();
    const initialZoom = Math.max(3, Math.min(mapReference.zoom - 2, 17));
    mainLeafletMap = leaflet.map(mapFrame, {
      center: [mapReference.latitude, mapReference.longitude],
      zoom: initialZoom,
      zoomControl: false,
      scrollWheelZoom: true,
      dragging: true,
      doubleClickZoom: true,
      keyboard: false,
      minZoom: 3,
      maxZoom: 19
    });

    const satelliteLayer = leaflet.tileLayer(SATELLITE_TILE_URL, {
      maxZoom: 19,
      attribution: "Tiles &copy; Esri"
    });
    const streetLayer = leaflet.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    });
    const terrainLayer = leaflet.tileLayer(TERRAIN_TILE_URL, {
      maxZoom: 19,
      attribution: "Tiles &copy; Esri"
    });
    mainMapLayers = {
      satellite: satelliteLayer,
      hybrid: satelliteLayer,
      roadmap: streetLayer,
      terrain: terrainLayer
    };
    activeMainMapLayer = mainMapLayers[mapReference.map_type] || satelliteLayer;
    activeMainMapLayer.addTo(mainLeafletMap);

    leaflet.control.zoom({ position: "topleft" }).addTo(mainLeafletMap);
    const zoomControl = mapFrame.querySelector(".leaflet-control-zoom");
    zoomControl.querySelector(".leaflet-control-zoom-in").setAttribute("aria-label", "Acercar mapa");
    zoomControl.querySelector(".leaflet-control-zoom-out").setAttribute("aria-label", "Alejar mapa");
    leaflet.control.layers(
      { Satélite: satelliteLayer, Calles: streetLayer, Terreno: terrainLayer },
      null,
      { collapsed: true, position: "topleft" }
    ).addTo(mainLeafletMap);
    const layersControl = mapFrame.querySelector(".leaflet-control-layers-toggle");
    layersControl.setAttribute("aria-label", "Elegir capa del mapa");
    layersControl.title = "Capas del mapa";
    mainLeafletMap.on("baselayerchange", (event) => {
      activeMainMapLayer = event.layer;
    });
    renderBusinessMarkers(leaflet);
  } catch (error) {
    console.error("No se pudo cargar el mapa navegable de Parral.", error);
    showToast("No se pudo cargar el mapa. Revisa tu conexión a internet e inténtalo de nuevo.");
  }
}

function renderBusinessMarkers(leaflet = window.L) {
  businessMarkers.forEach((marker) => mainLeafletMap?.removeLayer(marker));
  businessMarkers.clear();
  if (!mainLeafletMap || !leaflet) return;
  const mapCategoryFilterActive = !mapCategoryFilter.hidden;
  shops.forEach((shop) => {
    if (mapCategoryFilterActive && !mapOnlyCategoryIds.has(shop.categoryId)) return;
    const [longitude, latitude] = shop.coordinates;
    if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return;
    const marker = leaflet.marker([latitude, longitude], {
      title: shop.name,
      alt: shop.name,
      ...(mapCategoryFilterActive ? { icon: createBusinessMapIcon(leaflet, shop) } : {})
    }).addTo(mainLeafletMap);
    if (mapCategoryFilterActive) {
      marker.bindTooltip(escapeHtml(shop.name), {
        permanent: true,
        direction: "top",
        offset: [0, -18],
        className: "business-map-marker-label"
      });
      marker.bindPopup(renderBusinessMapPopup(shop), {
        maxWidth: 300,
        className: "business-map-popup-container"
      });
      if (shop.storyCount) {
        marker.on("popupopen", () => {
          const storyButton = marker.getPopup()?.getElement()?.querySelector("[data-view-stories]");
          storyButton?.addEventListener("click", (event) => {
            event.preventDefault();
            event.stopPropagation();
            marker.closePopup();
            void openStoryViewer(shop.id);
          });
        });
      }
    } else {
      marker.on("click", () => selectShop(shop.id));
    }
    businessMarkers.set(shop.id, marker);
  });
}

function createBusinessMapIcon(leaflet, shop) {
  return leaflet.divIcon({
    className: "business-map-marker",
    html: `<span class="business-map-marker-glyph" aria-hidden="true">${businessCategoryGlyph(shop)}</span>`,
    iconSize: [38, 38],
    iconAnchor: [19, 19]
  });
}

function businessCategoryGlyph(shop) {
  const category = categories.find((item) => item.id === shop.categoryId);
  const categoryName = normalizeSearch(category?.name || shop.category || "");
  if (/restaurante|comida|cafeter|panader|pasteler/.test(categoryName)) return "🍴";
  if (/farmacia|salud|clinica|medic/.test(categoryName)) return "✚";
  if (/supermerc|almacen|mercado|minimarket/.test(categoryName)) return "🛒";
  if (/ferreter|construccion/.test(categoryName)) return "🔨";
  if (/pub|bar|discoteca/.test(categoryName)) return "🍺";
  if (/hotel|hosped|alojamiento/.test(categoryName)) return "🛏";
  if (/evento|turismo|entretencion/.test(categoryName)) return "🎉";
  return "📍";
}

function renderBusinessMapPopup(shop) {
  const address = shop.address?.trim() || "Dirección no informada";
  const phone = shop.phone?.trim() || "";
  const phoneHref = phone.replace(/[^\d+]/g, "");
  const profileImageUrl = shop.logoThumbnail || shop.logoImage || "";
  const profileImage = profileImageUrl
    ? `<img src="${escapeHtml(safeUrl(profileImageUrl))}" alt="" />`
    : `<span aria-hidden="true">${escapeHtml(shop.name.slice(0, 1).toUpperCase())}</span>`;
  const profilePhoto = shop.storyCount
    ? `<button class="map-business-popup-avatar has-stories" type="button" data-view-stories="${escapeHtml(shop.id)}" aria-label="Ver ${shop.storyCount} ${shop.storyCount === 1 ? "historia" : "historias"} de ${escapeHtml(shop.name)}">${profileImage}</button>`
    : `<span class="map-business-popup-avatar" aria-hidden="true">${profileImage}</span>`;
  const storyIndicator = shop.storyCount
    ? `<small class="map-business-popup-story-indicator">${shop.storyCount} ${shop.storyCount === 1 ? "historia" : "historias"} disponibles</small>`
    : "";
  const phoneDetails = phone && phoneHref
    ? `<a href="tel:${escapeHtml(phoneHref)}">${escapeHtml(phone)}</a>`
    : "<strong>No informado</strong>";
  return `
    <article class="map-business-popup">
      <header>
        ${profilePhoto}
        <div class="map-business-popup-heading">
          <strong>${escapeHtml(shop.name)}</strong>
          ${storyIndicator}
        </div>
      </header>
      <p><small>Dirección</small><strong>${escapeHtml(address)}</strong></p>
      <p><small>Teléfono</small>${phoneDetails}</p>
    </article>
  `;
}

function renderMapCategoryFilter() {
  const collapsed = mapCategoryFilter.classList.contains("is-collapsed");
  const categoryOptions = categories
    .map((category) => {
      const shopCount = getCategoryShops(category.id).length;
      return `
        <label class="map-category-option">
          <input type="checkbox" data-map-category="${escapeHtml(category.id)}" ${mapOnlyCategoryIds.has(category.id) ? "checked" : ""} />
          <span>${escapeHtml(category.name)}</span>
          <small>${shopCount}</small>
        </label>
      `;
    })
    .join("");
  mapCategoryFilter.innerHTML = `
    <div class="map-category-filter-heading">
      <h2>Locales en el mapa</h2>
      <p>Elige las categorías que quieres ver.</p>
      <button
        class="map-category-filter-toggle"
        type="button"
        data-action="toggle-map-category-list"
        aria-expanded="${!collapsed}"
        aria-label="${collapsed ? "Mostrar categorías" : "Ocultar categorías"}"
      >${collapsed ? "⌄" : "⌃"}</button>
    </div>
    <div class="map-category-options">
      ${categoryOptions || '<p class="map-category-empty">No hay categorías registradas.</p>'}
    </div>
  `;
}

function setMapCategoryFilterCollapsed(collapsed) {
  mapCategoryFilter.classList.toggle("is-collapsed", collapsed);
  const toggle = mapCategoryFilter.querySelector('[data-action="toggle-map-category-list"]');
  if (toggle) {
    toggle.setAttribute("aria-expanded", String(!collapsed));
    toggle.setAttribute("aria-label", collapsed ? "Mostrar categorías" : "Ocultar categorías");
    toggle.textContent = collapsed ? "⌄" : "⌃";
  }
  window.requestAnimationFrame(clampMapCategoryFilterPosition);
}

function clampMapCategoryFilterPosition() {
  if (!mapCategoryFilter.style.left || !mapCategoryFilter.style.top) return;
  const bounds = mapCategoryFilter.getBoundingClientRect();
  const left = Math.max(0, Math.min(bounds.left, window.innerWidth - bounds.width));
  const top = Math.max(0, Math.min(bounds.top, window.innerHeight - bounds.height));
  mapCategoryFilter.style.left = `${left}px`;
  mapCategoryFilter.style.top = `${top}px`;
}

function updateMapView(reference, { updateHome = false } = {}) {
  mapReference = { ...reference };
  if (updateHome) homeMapReference = { ...reference };
  if (mainLeafletMap) {
    const nextLayer = mainMapLayers?.[mapReference.map_type] || mainMapLayers?.satellite;
    if (nextLayer && activeMainMapLayer !== nextLayer) {
      if (activeMainMapLayer && mainLeafletMap.hasLayer(activeMainMapLayer)) {
        mainLeafletMap.removeLayer(activeMainMapLayer);
      }
      nextLayer.addTo(mainLeafletMap);
      activeMainMapLayer = nextLayer;
    }
    mainLeafletMap.setView([mapReference.latitude, mapReference.longitude], mapReference.zoom, {
      animate: true
    });
  }
}

function removePortalBusinesses(businessIds) {
  const removedIds = new Set(businessIds);
  shops = shops.filter((shop) => !removedIds.has(shop.id));
  featuredShops = featuredShops.filter((shop) => !removedIds.has(shop.id));
  removedIds.forEach((businessId) => {
    const marker = businessMarkers.get(businessId);
    if (marker) mainLeafletMap?.removeLayer(marker);
    businessMarkers.delete(businessId);
  });
  if (state.shopId && removedIds.has(state.shopId)) {
    state.shopId = null;
    state.categoryId = null;
  }
  renderCategories();
  renderPanel();
}

async function refreshPortalDirectory() {
  const updatedPortal = await loadLocalPortal();
  categories = updatedPortal.categories;
  shops = updatedPortal.shops;
  featuredShops = updatedPortal.featuredShops;
  eventFlashPosts = updatedPortal.eventFlashPosts || [];
  motionMedia = updatedPortal.motionMedia || [];
  superfeaturedBanners = updatedPortal.superfeaturedBanners || [];
  sitePopups = updatedPortal.sitePopups || [];
  mapReference = updatedPortal.mapReference;
  availablePlans = updatedPortal.plans || [];
  siteMode = updatedPortal.siteMode || "paid";
  featuredPricePerPublication = updatedPortal.featuredPricePerPublication || 0;
  superfeaturedBannerDailyPrice = updatedPortal.superfeaturedBannerDailyPrice || 0;
  if (
    state.shopId
    && !shops.some((shop) => shop.id === state.shopId)
    && !featuredShops.some((shop) => shop.id === state.shopId)
  ) {
    state.shopId = null;
    state.categoryId = null;
  }
  renderBusinessMarkers();
  renderCategories();
  renderFeaturedCarousel();
  renderMotionMedia();
  renderPanel();
}

void initializeMainMap();

function updateParralDateTime() {
  const now = new Date();
  const date = new Intl.DateTimeFormat("es-CL", {
    timeZone: "America/Santiago",
    weekday: "short",
    day: "2-digit",
    month: "short",
    year: "numeric"
  }).format(now);
  const time = new Intl.DateTimeFormat("es-CL", {
    timeZone: "America/Santiago",
    hour: "2-digit",
    minute: "2-digit"
  }).format(now);
  parralDateTime.textContent = `${date} · ${time}`;
  parralDateTime.dateTime = now.toISOString();
}

function describeWeather(code, isDay) {
  if (code === 0) return { icon: isDay ? "☀" : "☾", text: "Despejado" };
  if (code === 1) return { icon: "🌤", text: "Mayormente despejado" };
  if (code === 2) return { icon: "⛅", text: "Parcialmente nublado" };
  if (code === 3) return { icon: "☁", text: "Nublado" };
  if (code === 45 || code === 48) return { icon: "≋", text: "Niebla" };
  if ([51, 53, 55, 56, 57].includes(code)) return { icon: "🌦", text: "Llovizna" };
  if ([61, 63, 65, 66, 67, 80, 81, 82].includes(code)) return { icon: "🌧", text: "Lluvia" };
  if ([71, 73, 75, 77, 85, 86].includes(code)) return { icon: "❄", text: "Nieve" };
  if ([95, 96, 99].includes(code)) return { icon: "⛈", text: "Tormenta" };
  return { icon: "☁", text: "Variable" };
}

async function fetchPublicJson(url, source) {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), 10_000);
  try {
    const response = await fetch(url, { cache: "no-store", signal: controller.signal });
    if (!response.ok) throw new Error(`${source} respondió ${response.status}.`);
    return await response.json();
  } finally {
    window.clearTimeout(timeoutId);
  }
}

async function refreshWeather() {
  const query = new URLSearchParams({
    latitude: String(homeMapReference.latitude),
    longitude: String(homeMapReference.longitude),
    current: "temperature_2m,weather_code,is_day",
    timezone: "America/Santiago"
  });

  try {
    const weather = await fetchPublicJson(`https://api.open-meteo.com/v1/forecast?${query}`, "Open-Meteo");
    const temperature = weather.current?.temperature_2m;
    const code = weather.current?.weather_code;
    if (!Number.isFinite(temperature) || !Number.isFinite(code)) {
      throw new Error("Open-Meteo no devolvió las condiciones actuales del tiempo.");
    }
    const summary = describeWeather(code, weather.current.is_day === 1);
    weatherIcon.textContent = summary.icon;
    weatherValue.textContent = `${Math.round(temperature)} °C · ${summary.text}`;
  } catch (error) {
    weatherValue.textContent = "No disponible";
    console.error("No se pudo cargar el clima actual de Parral desde Open-Meteo.", error);
  }
}

updateParralDateTime();
window.setInterval(updateParralDateTime, 30_000);
void refreshWeather();
window.setInterval(() => { void refreshWeather(); }, 30 * 60 * 1000);

const getCategoryShops = (categoryId) => shops.filter((shop) => shop.categoryId === categoryId);
const getSelectedShop = () =>
  shops.find((shop) => shop.id === state.shopId)
  || featuredShops.find((shop) => shop.id === state.shopId);

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("toast-visible");
  window.clearTimeout(showToast.timeout);
  showToast.timeout = window.setTimeout(() => toast.classList.remove("toast-visible"), 3200);
}

const confirmationActionPattern = /\b(guardar|actualizar|editar|eliminar|crear|publicar|agregar|cargar|confirmar|registrar|solicitar|promocionar|destacar|aprobar|enviar a revisión)\b/i;

document.addEventListener("submit", (event) => {
  const form = event.target;
  const submitter = event.submitter || form.querySelector('button[type="submit"], input[type="submit"]');
  const action = submitter?.textContent?.trim() || submitter?.value?.trim() || "";
  if (!confirmationActionPattern.test(action)) return;
  if (!window.confirm(`¿Confirmas la acción: ${action.replace(/\s+/g, " ")}?`)) {
    event.preventDefault();
    event.stopImmediatePropagation();
  }
}, true);

document.addEventListener("click", (event) => {
  const button = event.target.closest(
    '[data-action="save-map-reference"], [data-publication-status], [data-confirm-featured-publications], [data-confirm-superfeatured-banner], [data-approve-superfeatured-banner]'
  );
  if (!button || button.type === "submit") return;
  const action = button.textContent.trim().replace(/\s+/g, " ");
  if (!window.confirm(`¿Confirmas la acción: ${action}?`)) {
    event.preventDefault();
    event.stopImmediatePropagation();
  }
}, true);

async function openStoryViewer(businessId) {
  try {
    const data = await loadBusinessStories(businessId);
    if (!data.stories.length && !data.can_add_story) {
      showToast("Inicia sesión como dueño del local o Administración para agregar una historia.");
      return;
    }
    storyViewer = {
      businessId,
      businessName: data.business_name,
      stories: data.stories,
      index: 0,
      canAdd: data.can_add_story,
      storiesRemaining: data.stories_remaining_today,
      composing: false,
      draftText: "",
      imageFile: null
    };
    renderStoryViewer();
    if (!storyViewerDialog.open) storyViewerDialog.showModal();
  } catch (error) {
    showToast(error.message);
  }
}

function renderStoryViewer() {
  if (!storyViewer) return;
  if (storyViewer.composing) {
    renderStoryComposer();
    return;
  }
  if (!storyViewer.stories.length) {
    storyViewerContent.innerHTML = `
      <div class="story-viewer-stage is-text">
        <div class="story-viewer-top">
          <div class="story-viewer-business"><strong>${escapeHtml(storyViewer.businessName)}</strong></div>
          <button type="button" class="story-viewer-close" data-story-close aria-label="Cerrar historia">×</button>
        </div>
        <p class="story-viewer-text">Este local aún no tiene historias activas.</p>
        <div class="story-viewer-controls">
          ${storyViewer.canAdd ? `<button type="button" data-story-add ${storyViewer.storiesRemaining < 1 ? "disabled title=\"Este local ya alcanzó el límite de 5 historias en las últimas 24 horas.\"" : ""}>+ Agregar historia</button>` : ""}
        </div>
      </div>
    `;
    return;
  }
  const story = storyViewer.stories[storyViewer.index];
  if (!story) return;
  const progress = storyViewer.stories.map((_, index) =>
    `<span class="story-progress-track"><i class="${index <= storyViewer.index ? "is-complete" : ""}"></i></span>`
  ).join("");
  const createdAt = new Date(story.created_at);
  const timeLabel = Number.isNaN(createdAt.getTime())
    ? ""
    : new Intl.DateTimeFormat("es-CL", { hour: "2-digit", minute: "2-digit" }).format(createdAt);

  storyViewerContent.innerHTML = `
    <div class="story-viewer-stage ${story.image_url ? "has-image" : "is-text"}">
      ${story.image_url ? `<img class="story-viewer-image" src="${escapeHtml(safeUrl(story.image_url))}" alt="Historia de ${escapeHtml(storyViewer.businessName)}" />` : ""}
      <div class="story-viewer-shade"></div>
      <div class="story-viewer-top">
        <div class="story-progress">${progress}</div>
        <div class="story-viewer-business">
          <strong>${escapeHtml(storyViewer.businessName)}</strong>
          <small>${escapeHtml(timeLabel)}</small>
        </div>
        <button type="button" class="story-viewer-close" data-story-close aria-label="Cerrar historia">×</button>
      </div>
      ${story.text ? `<p class="story-viewer-text">${escapeHtml(story.text)}</p>` : ""}
      <div class="story-viewer-controls">
        <button type="button" data-story-prev aria-label="Historia anterior" ${storyViewer.index === 0 ? "disabled" : ""}>‹</button>
        <span>${storyViewer.index + 1} / ${storyViewer.stories.length}</span>
        ${storyViewer.canAdd ? `<button type="button" data-story-add ${storyViewer.storiesRemaining < 1 ? "disabled title=\"Este local ya alcanzó el límite de 5 historias en las últimas 24 horas.\"" : ""}>+ Agregar historia</button>` : ""}
        ${story.can_delete ? `<button type="button" class="story-viewer-delete" data-story-delete="${escapeHtml(story.id)}">Eliminar</button>` : ""}
        <button type="button" data-story-next aria-label="Siguiente historia" ${storyViewer.index >= storyViewer.stories.length - 1 ? "disabled" : ""}>›</button>
      </div>
    </div>
  `;

  window.clearTimeout(storyViewerTimer);
  if (storyViewer.index < storyViewer.stories.length - 1) {
    storyViewerTimer = window.setTimeout(() => moveStoryViewer(1), 8000);
  }
}

function renderStoryComposer() {
  if (!storyViewer) return;
  const image = storyViewer.imagePreviewUrl
    ? `<img class="story-composer-image" src="${escapeHtml(storyViewer.imagePreviewUrl)}" alt="Vista previa de la historia" />`
    : "";
  storyViewerContent.innerHTML = `
    <section class="story-composer-stage ${image ? "has-image" : "is-text"}">
      <header class="story-composer-header">
        <div><strong>Agregar historia</strong><small>${escapeHtml(storyViewer.businessName)} · ${storyViewer.storiesRemaining} disponibles de 5</small></div>
        <button type="button" class="story-viewer-close" data-story-close aria-label="Cerrar">×</button>
      </header>
      <div class="story-composer-preview ${image ? "has-image" : ""}">
        ${image}
        <textarea data-story-text maxlength="500" placeholder="Escribe texto para tu historia…">${escapeHtml(storyViewer.draftText)}</textarea>
      </div>
      <div class="story-composer-actions">
        <label class="story-composer-image-button">＋ Agregar imagen<input data-story-image type="file" accept="image/jpeg,image/png,image/webp,image/gif" /></label>
        ${image ? '<button type="button" class="story-composer-remove-image" data-story-remove-image>Quitar imagen</button>' : ""}
        ${storyViewer.stories.length ? '<button type="button" class="story-composer-back" data-story-back>Volver a historias</button>' : ""}
        <button type="button" class="story-composer-publish" data-story-publish ${storyViewer.storiesRemaining < 1 ? "disabled" : ""}>Publicar</button>
      </div>
      <p class="story-composer-error" data-story-error role="alert"></p>
    </section>
  `;
}

async function publishBusinessStory() {
  if (!storyViewer || !storyViewer.canAdd || storyViewer.storiesRemaining < 1) return;
  const publishButton = storyViewerContent.querySelector("[data-story-publish]");
  const errorElement = storyViewerContent.querySelector("[data-story-error]");
  const text = storyViewer.draftText.trim();
  if (!text && !storyViewer.imageFile) {
    errorElement.textContent = "Escribe un texto o agrega una imagen.";
    return;
  }
  if (storyViewer.imageFile && storyViewer.imageFile.size > 10 * 1024 * 1024) {
    errorElement.textContent = "La imagen no puede superar 10 MB.";
    return;
  }

  publishButton.disabled = true;
  errorElement.textContent = "";
  try {
    const imageUrl = storyViewer.imageFile ? await uploadStoryImage(storyViewer.imageFile) : "";
    const result = await createStory({
      business_id: storyViewer.businessId,
      text,
      image_url: imageUrl
    });
    const businessId = storyViewer.businessId;
    if (storyViewer.imagePreviewUrl) URL.revokeObjectURL(storyViewer.imagePreviewUrl);
    storyViewer.imagePreviewUrl = "";
    storyViewer.imageFile = null;
    storyViewer.stories.push({ ...result.story, can_delete: true });
    storyViewer.index = storyViewer.stories.length - 1;
    storyViewer.storiesRemaining = result.stories_remaining_today;
    storyViewer.composing = false;
    renderStoryViewer();
    showToast("Historia publicada. Estará disponible durante 24 horas.");
    refreshPortalDirectory().catch((error) => {
      showToast(`La historia se publicó, pero no se pudo actualizar el catálogo: ${error.message}`);
    });
  } catch (error) {
    errorElement.textContent = error.message;
    publishButton.disabled = false;
  }
}

function moveStoryViewer(direction) {
  if (!storyViewer) return;
  window.clearTimeout(storyViewerTimer);
  storyViewer.index = Math.max(0, Math.min(storyViewer.stories.length - 1, storyViewer.index + direction));
  renderStoryViewer();
}

async function deleteStory(storyId) {
  if (!window.confirm("¿Eliminar esta historia? Esta acción no se puede deshacer.")) return;
  try {
    await deleteBusinessStory(storyId);
    if (storyViewer) {
      storyViewer.stories = storyViewer.stories.filter((story) => story.id !== storyId);
      if (!storyViewer.stories.length) {
        if (storyViewer.canAdd) {
          storyViewer.index = 0;
          renderStoryViewer();
        } else {
          storyViewerDialog.close();
          storyViewer = null;
        }
      } else {
        storyViewer.index = Math.min(storyViewer.index, storyViewer.stories.length - 1);
        renderStoryViewer();
      }
    }
    if (clientAccount) await refreshPublisherAccount();
    await refreshPortalDirectory();
    showToast("Historia eliminada.");
  } catch (error) {
    showToast(error.message);
  }
}

function closeSearchSuggestions() {
  searchSuggestions.hidden = true;
  searchInput.setAttribute("aria-expanded", "false");
}

function renderSearchSuggestions(query = "") {
  const normalizedQuery = normalizeSearch(query);
  const matchingCategories = categories
    .filter((category) => category.showInExplore !== false)
    .filter((category) => !normalizedQuery || normalizeSearch(`${category.name} ${category.eyebrow}`).includes(normalizedQuery))
    .slice(0, 5);
  const matchingShops = normalizedQuery
    ? shops.filter((shop) =>
      normalizeSearch(`${shop.name} ${shop.category} ${shop.address}`).includes(normalizedQuery)
    ).slice(0, 5)
    : [];
  const categoryGroup = matchingCategories.length
    ? `
      <div class="search-suggestion-group">
        <p class="search-suggestion-heading">CATEGORÍAS</p>
        ${matchingCategories.map((category) => `
          <button class="search-suggestion" type="button" role="option" data-search-category="${escapeHtml(category.id)}">
            <img src="${escapeHtml(safeUrl(category.imageThumbnail || category.image))}" alt="" />
            <span class="search-suggestion-copy"><strong>${escapeHtml(category.name)}</strong><small>${escapeHtml(category.eyebrow || "Explora esta categoría")}</small></span>
          </button>
        `).join("")}
      </div>
    `
    : "";
  const shopGroup = matchingShops.length
    ? `
      <div class="search-suggestion-group">
        <p class="search-suggestion-heading">LOCALES</p>
        ${matchingShops.map((shop) => `
          <button class="search-suggestion" type="button" role="option" data-search-shop="${escapeHtml(shop.id)}">
            ${shop.coverImage ? `<img src="${escapeHtml(safeUrl(shop.coverThumbnail || shop.coverImage))}" alt="" />` : ""}
            <span class="search-suggestion-copy"><strong>${escapeHtml(shop.name)}</strong><small>${escapeHtml(shop.category)}</small></span>
          </button>
        `).join("")}
      </div>
    `
    : "";

  searchSuggestions.innerHTML = categoryGroup + shopGroup || `
    <p class="search-suggestion-empty">${normalizedQuery ? "No encontramos coincidencias." : "Aún no hay categorías en el directorio."}</p>
  `;
  searchSuggestions.hidden = false;
  searchInput.setAttribute("aria-expanded", "true");
}

function renderCategories() {
  const visibleCategories = categories.filter((category) => category.showInExplore !== false);
  if (!visibleCategories.length) {
    delete categoryCarousel.dataset.originalCount;
    delete categoryCarousel.dataset.originalWidth;
    categoryCarousel.innerHTML = `
      <div class="category-empty-state">
        <span class="empty-state-icon" aria-hidden="true">✦</span>
        <span><strong>Tu recorrido empieza aquí</strong><small>Las categorías con sus imágenes aparecerán en este espacio.</small></span>
      </div>
    `;
    return;
  }

  categoryCarousel.innerHTML = visibleCategories
    .map((category) => {
      const count = getCategoryShops(category.id).length;
      return `
        <button
          class="category-card ${state.categoryId === category.id ? "is-selected" : ""}"
          type="button"
          data-category="${escapeHtml(category.id)}"
          aria-pressed="${state.categoryId === category.id}"
        >
          <img class="category-card-image" src="${escapeHtml(safeUrl(category.imageThumbnail || category.image))}" alt="" loading="lazy" />
          <span class="category-card-shade"></span>
          <span class="category-card-copy">
            <span class="category-eyebrow">${escapeHtml(category.eyebrow)}</span>
            <strong>${escapeHtml(category.name)}</strong>
            <span class="category-card-count">${count} ${count === 1 ? "local" : "locales"} <span aria-hidden="true">↗</span></span>
          </span>
        </button>
      `;
    })
    .join("");
  prepareCategoryCarouselLoop();
  if (!state.categoryId) {
    categoryCarousel.scrollLeft = Number(categoryCarousel.dataset.originalWidth || 0);
  }
}

function prepareCategoryCarouselLoop() {
  categoryCarousel.querySelectorAll(".category-card-clone").forEach((clone) => clone.remove());
  const cards = Array.from(categoryCarousel.querySelectorAll(":scope > .category-card"));
  delete categoryCarousel.dataset.originalCount;
  delete categoryCarousel.dataset.originalWidth;
  if (!cards.length) return;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    categoryCarousel.scrollLeft = 0;
    return;
  }

  const gap = Number.parseFloat(getComputedStyle(categoryCarousel).gap) || 0;
  const originalWidth = cards.reduce(
    (width, card) => width + card.getBoundingClientRect().width + gap,
    0
  );
  if (originalWidth <= categoryCarousel.clientWidth) {
    categoryCarousel.scrollLeft = 0;
    return;
  }

  categoryCarousel.dataset.originalCount = String(cards.length);
  categoryCarousel.dataset.originalWidth = String(originalWidth);
  const cloneCard = (card) => {
    const clone = card.cloneNode(true);
    const visualClone = document.createElement("div");
    visualClone.className = `${card.className} category-card-clone`;
    visualClone.setAttribute("aria-hidden", "true");
    visualClone.innerHTML = card.innerHTML;
    return visualClone;
  };
  const clonesBefore = document.createDocumentFragment();
  cards.forEach((card) => clonesBefore.append(cloneCard(card)));
  categoryCarousel.prepend(clonesBefore);
  cards.forEach((card) => categoryCarousel.append(cloneCard(card)));
  categoryCarousel.scrollLeft = originalWidth;
}

let categoryAutoplayPausedUntil = 0;
let categoryAutoplayLastFrame = 0;
let categorySelectionTimer = 0;
let categoryOpeningOverlay = null;
let categoryOpeningSource = null;

function animateCategoryCarousel(timestamp) {
  const elapsed = Math.min(timestamp - categoryAutoplayLastFrame, 50);
  categoryAutoplayLastFrame = timestamp;
  const originalCount = Number(categoryCarousel.dataset.originalCount || 0);
  if (
    originalCount > 0
    && !document.hidden
    && !app.classList.contains("has-panel")
    && !window.matchMedia("(prefers-reduced-motion: reduce)").matches
    && Date.now() >= categoryAutoplayPausedUntil
    && !categoryCarousel.matches(":hover, :focus-within, .is-dragging")
  ) {
    const cards = Array.from(categoryCarousel.children).slice(originalCount, originalCount * 2);
    const gap = Number.parseFloat(getComputedStyle(categoryCarousel).gap) || 0;
    const originalWidth = cards.reduce(
      (width, card) => width + card.getBoundingClientRect().width + gap,
      0
    );
    categoryCarousel.classList.add("is-autoplaying");
    categoryCarousel.scrollLeft -= elapsed * 0.016;
    if (categoryCarousel.scrollLeft <= 0) {
      categoryCarousel.scrollLeft += originalWidth;
    }
  } else {
    categoryCarousel.classList.remove("is-autoplaying");
  }
  requestAnimationFrame(animateCategoryCarousel);
}

window.addEventListener("resize", () => {
  requestAnimationFrame(prepareCategoryCarouselLoop);
});

function formatNewsDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Fecha no disponible";
  return new Intl.DateTimeFormat("es-CL", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit"
  }).format(date);
}

function renderNewsFeed() {
  const count = newsItems.length;
  newsCarousel.classList.toggle("is-centered", count > 0 && count < 5);
  newsStatus.textContent = `${count} ${count === 1 ? "noticia oficial" : "noticias oficiales"}`;

  if (!count) {
    newsCarousel.innerHTML = `
      <p class="news-empty-state">No hay noticias oficiales disponibles en este momento.</p>
    `;
    return;
  }

  newsCarousel.innerHTML = newsItems
    .map((item) => `
      <button class="news-card" type="button" data-news-id="${escapeHtml(item.id)}" aria-label="Leer noticia: ${escapeHtml(item.title)}">
        <span class="news-card-image">
          ${item.imageUrl ? `<img src="${escapeHtml(safeUrl(item.imageUrl))}" alt="" loading="lazy" />` : '<span class="news-card-image-fallback" aria-hidden="true">📰</span>'}
          <span class="news-card-shade"></span>
          <span class="news-card-copy">
            <strong>${escapeHtml(item.title)}</strong>
            ${item.createdAt && Number.isFinite(Date.parse(item.createdAt))
              ? `<time datetime="${escapeHtml(item.createdAt)}">${escapeHtml(formatNewsDate(item.createdAt))}</time>`
              : ""}
          </span>
        </span>
      </button>
    `)
    .join("");
}

function renderFeaturedCarousel() {
  if (!featuredShops.length && !eventFlashPosts.length) {
    featuredCarousel.innerHTML = `
      <p class="featured-empty-state">Las publicaciones seleccionadas aparecerán aquí.</p>
    `;
    return;
  }

  featuredCarousel.innerHTML = [
    ...featuredShops.map((shop, index) => `
      <div class="featured-card-shell${shop.storyCount ? " has-active-stories" : ""}" style="--featured-card-index:${index % 6}">
        <button
          class="featured-card${shop.storyCount ? " has-active-stories" : ""}"
          type="button"
          data-featured-shop="${escapeHtml(shop.id)}"
          aria-label="Abrir ficha de ${escapeHtml(shop.name)}"
        >
          <span class="featured-card-image">
            ${shop.coverImage ? `<img src="${escapeHtml(safeUrl(shop.coverThumbnail || shop.coverImage))}" alt="" loading="lazy" />` : ""}
            <span class="featured-card-ribbon">${shop.storyCount ? "HISTORIAS ACTIVAS" : shop.categoryId === "eventos" || shop.hasActiveFeaturedEvent ? "EVENTO ESPECIAL" : "✦ SELECCIÓN"}</span>
            ${shop.storyCount ? `<span class="featured-story-badge">${shop.storyCount} ${shop.storyCount === 1 ? "historia" : "historias"}</span>` : ""}
          </span>
          <span class="featured-card-copy">
            <strong>${escapeHtml(shop.name)}</strong>
            <small>${escapeHtml(shop.category.split("·")[0].trim())} · ${escapeHtml(shop.address)}</small>
          </span>
        </button>
        ${shop.storyCount ? `<button class="featured-story-avatar" type="button" data-view-stories="${escapeHtml(shop.id)}" aria-label="Ver ${shop.storyCount} ${shop.storyCount === 1 ? "historia" : "historias"} de ${escapeHtml(shop.name)}">${shop.logoImage ? `<img src="${escapeHtml(safeUrl(shop.logoThumbnail || shop.logoImage))}" alt="" loading="lazy" />` : escapeHtml(shop.name.slice(0, 1).toUpperCase())}</button>` : ""}
      </div>
    `),
    ...eventFlashPosts.map((post, index) => `
      <button class="featured-card event-flash-card" type="button"
        data-event-flash="${escapeHtml(post.id)}" style="--featured-card-index:${index % 6}"
        aria-label="Ver EventoFlash: ${escapeHtml(post.title)}">
        <span class="featured-card-image">
          ${post.imageUrl ? `<img src="${escapeHtml(safeUrl(post.imageUrl))}" alt="" loading="lazy" />` : ""}
          <span class="featured-card-ribbon">⚡ EVENTOFLASH</span>
        </span>
        <span class="featured-card-copy">
          <strong>${escapeHtml(post.title)}</strong>
          <small>${escapeHtml(post.durationDays)} días · publicación especial</small>
        </span>
      </button>
    `)
  ].join("");
}

function renderMotionMedia() {
  const slot = document.querySelector("#motion-media-slot");
  const placeholder = slot?.querySelector(".motion-media-placeholder");
  const grid = document.querySelector("#motion-media-grid");
  if (!slot || !placeholder || !grid) return;

  const shuffledMedia = [...motionMedia];
  for (let index = shuffledMedia.length - 1; index > 0; index -= 1) {
    const randomIndex = Math.floor(Math.random() * (index + 1));
    [shuffledMedia[index], shuffledMedia[randomIndex]] = [
      shuffledMedia[randomIndex],
      shuffledMedia[index]
    ];
  }

  const orderedMedia = [...superfeaturedBanners, ...shuffledMedia];
  const cards = orderedMedia.map((item) => {
    let mediaMarkup = "";
    if (item.type === "youtube" && /^[A-Za-z0-9_-]{11}$/.test(item.url)) {
      mediaMarkup = `
        <iframe src="https://www.youtube-nocookie.com/embed/${encodeURIComponent(item.url)}?rel=0"
          title="Video de YouTube" loading="lazy" referrerpolicy="strict-origin-when-cross-origin"
          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
          allowfullscreen></iframe>`;
    } else if (
      (item.type === "gif" || item.type === "video")
      && /^\/uploads\/motion\/[a-f0-9]{32}\.(?:gif|mp4|webm)$/.test(item.url)
    ) {
      const source = escapeHtml(safeUrl(item.url));
      mediaMarkup = item.type === "gif"
        ? `<img src="${source}" alt="${item.isSuperfeatured ? escapeHtml(item.title) : ""}" loading="lazy" decoding="async" />`
        : `<video src="${source}" controls muted autoplay loop playsinline preload="metadata"></video>`;
    }
    if (!mediaMarkup) return "";
    const targetUrl = item.type === "gif" ? safeUrl(item.targetUrl) : "#";
    const linkedMedia = targetUrl !== "#"
      ? `<a class="motion-media-link" href="${escapeHtml(targetUrl)}" target="_blank" rel="noopener noreferrer" aria-label="${item.isSuperfeatured ? `Ver banner ${escapeHtml(item.title)}` : "Abrir la página vinculada al GIF en una pestaña nueva"}">${mediaMarkup}</a>`
      : mediaMarkup;
    return `<article class="motion-media-card${item.isSuperfeatured ? " is-superfeatured-banner" : ""}">${linkedMedia}${item.isSuperfeatured ? '<span class="superfeatured-banner-label">SUPERDESTACADO</span>' : ""}</article>`;
  }).join("");

  const hasMedia = Boolean(cards);
  slot.dataset.hasMedia = String(hasMedia);
  placeholder.hidden = hasMedia;
  grid.hidden = !hasMedia;
  grid.innerHTML = cards;
  layoutMotionMediaLayers();
}

function renderSitePopupSlide() {
  const popup = sitePopups[sitePopupIndex];
  if (!popup || !sitePopupContent) return;
  sitePopupContent.innerHTML = `
    <img class="site-popup-image" src="${escapeHtml(safeUrl(popup.imageUrl))}" alt="${escapeHtml(popup.title || "Evento destacado")}" />
    ${sitePopups.length > 1 ? `
      <button class="site-popup-navigation site-popup-previous" type="button" data-site-popup-previous aria-label="Popup anterior">‹</button>
      <button class="site-popup-navigation site-popup-next" type="button" data-site-popup-next aria-label="Popup siguiente">›</button>
    ` : ""}
  `;
}

function moveSitePopup(direction) {
  if (sitePopups.length < 2) return;
  sitePopupIndex = (sitePopupIndex + direction + sitePopups.length) % sitePopups.length;
  renderSitePopupSlide();
}

function showInitialSitePopup() {
  if (!sitePopups.length || dialog.open || !sitePopupDialog) return;
  sitePopupIndex = 0;
  renderSitePopupSlide();
  sitePopupDialog.showModal();
  sitePopupDialog.querySelector("[data-site-popup-close]")?.focus();
  if (sitePopups.length > 1) {
    sitePopupTimer = window.setInterval(() => {
      if (sitePopupDialog.open && !document.hidden) moveSitePopup(1);
    }, 6500);
  }
}

function setMotionMediaLayerActive(layer, active) {
  layer.classList.toggle("is-active", active);
  layer.setAttribute("aria-hidden", String(!active));

  layer.querySelectorAll("video").forEach((video) => {
    if (active) {
      if (!video.hasAttribute("autoplay")) return;
      const playPromise = video.play();
      playPromise?.catch((error) => {
        if (error.name !== "AbortError" && error.name !== "NotAllowedError") {
          console.error("No se pudo reanudar el video de contenido dinámico.", error);
        }
      });
      return;
    }
    video.pause();
  });

  layer.querySelectorAll("iframe").forEach((frame) => {
    if (active) {
      if (!frame.hasAttribute("src") && frame.dataset.motionSrc) {
        frame.src = frame.dataset.motionSrc;
      }
      return;
    }
    if (frame.hasAttribute("src")) {
      frame.dataset.motionSrc = frame.getAttribute("src");
      frame.removeAttribute("src");
    }
  });
}

function layoutMotionMediaLayers() {
  const grid = document.querySelector("#motion-media-grid");
  if (!grid || grid.hidden) return;

  const cards = Array.from(grid.querySelectorAll(".motion-media-card"));
  if (!cards.length) return;

  const rowsPerLayer = window.matchMedia("(max-width: 600px)").matches ? 3 : 2;
  const cardWidth = cards[0].getBoundingClientRect().width;
  if (!cardWidth || !grid.clientWidth) return;
  const gap = Number.parseFloat(getComputedStyle(grid).columnGap) || 0;
  const columns = Math.max(1, Math.floor((grid.clientWidth + gap) / (cardWidth + gap)));
  const layoutKey = `${columns}:${rowsPerLayer}`;
  const layers = Array.from(grid.querySelectorAll(".motion-media-layer"));
  if (grid.dataset.motionLayout === layoutKey && layers.length) return;

  const activeLayer = grid.querySelector(".motion-media-layer.is-active");
  const activeIndex = activeLayer
    ? Number.parseInt(activeLayer.dataset.pageIndex || "0", 10)
    : motionMediaLayerIndex;
  const cardsPerLayer = columns * rowsPerLayer;
  const nextLayers = [];
  for (let offset = 0; offset < cards.length; offset += cardsPerLayer) {
    const layer = document.createElement("div");
    layer.className = "motion-media-layer";
    layer.dataset.pageIndex = String(nextLayers.length);
    cards.slice(offset, offset + cardsPerLayer).forEach((card) => layer.append(card));
    nextLayers.push(layer);
  }

  motionMediaLayerIndex = Math.min(activeIndex, nextLayers.length - 1);
  grid.replaceChildren(...nextLayers);
  grid.dataset.motionLayout = layoutKey;
  nextLayers.forEach((layer, index) => {
    setMotionMediaLayerActive(layer, index === motionMediaLayerIndex);
  });
}

function advanceMotionMediaLayer() {
  const grid = document.querySelector("#motion-media-grid");
  const layers = grid ? Array.from(grid.querySelectorAll(".motion-media-layer")) : [];
  if (layers.length < 2) return;

  setMotionMediaLayerActive(layers[motionMediaLayerIndex], false);
  motionMediaLayerIndex = (motionMediaLayerIndex + 1) % layers.length;
  setMotionMediaLayerActive(layers[motionMediaLayerIndex], true);
}

async function loadNews() {
  newsCarousel.setAttribute("aria-busy", "true");
  newsStatus.textContent = "Actualizando noticias…";
  try {
    const response = await loadNewsFeed();
    newsItems = Array.isArray(response.news) ? response.news : [];
    renderNewsFeed();
  } catch (error) {
    newsItems = [];
    newsStatus.textContent = "No se pudieron actualizar las noticias recientes.";
    newsCarousel.innerHTML = `
      <div class="news-empty-state">
        <span>${escapeHtml(error.message)}</span>
        <button type="button" data-action="retry-news">Reintentar</button>
      </div>
    `;
    console.error("No se pudieron cargar las noticias:", error);
  } finally {
    newsCarousel.removeAttribute("aria-busy");
  }
}

function advanceNewsCarousel() {
  if (
    document.hidden
    || newsDialog.open
    || newsCarousel.contains(document.activeElement)
    || window.matchMedia("(prefers-reduced-motion: reduce)").matches
  ) {
    return;
  }
  const maximumScroll = newsCarousel.scrollWidth - newsCarousel.clientWidth;
  const firstCard = newsCarousel.querySelector(".news-card");
  if (maximumScroll <= 1 || !firstCard) return;
  if (newsCarousel.scrollLeft >= maximumScroll - 2) {
    newsCarousel.scrollTo({ left: 0, behavior: "smooth" });
    return;
  }
  const gap = Number.parseFloat(getComputedStyle(newsCarousel).columnGap) || 0;
  newsCarousel.scrollBy({ left: firstCard.clientWidth + gap, behavior: "smooth" });
}

function advanceFeaturedCarousel() {
  if (
    document.hidden
    || dialog.open
    || featuredCarousel.contains(document.activeElement)
    || activePortalHint?.target.closest("#featured-carousel")
    || window.matchMedia("(prefers-reduced-motion: reduce)").matches
  ) {
    return;
  }
  const maximumScroll = featuredCarousel.scrollWidth - featuredCarousel.clientWidth;
  const cards = featuredCarousel.querySelectorAll(".featured-card");
  if (maximumScroll <= 1 || !cards.length) return;
  if (featuredCarousel.scrollLeft >= maximumScroll - 2) {
    featuredCarousel.scrollTo({ left: 0, behavior: "smooth" });
    return;
  }
  const gap = Number.parseFloat(getComputedStyle(featuredCarousel).columnGap) || 0;
  featuredCarousel.scrollBy({
    left: cards[0].clientWidth + gap,
    behavior: "smooth"
  });
}

function portalHintTargetIsVisible(target) {
  if (!target?.isConnected || target.disabled) return false;
  for (let element = target; element; element = element.parentElement) {
    if (element.hidden || getComputedStyle(element).display === "none") return false;
  }
  const rect = target.getBoundingClientRect();
  return rect.width > 0
    && rect.height > 0
    && rect.right > 0
    && rect.bottom > 0
    && rect.left < window.innerWidth
    && rect.top < window.innerHeight;
}

function updatePortalFeatureHintPosition() {
  if (!activePortalHint) return;
  const { target, element, arrow } = activePortalHint;
  if (!portalHintTargetIsVisible(target)) {
    hidePortalFeatureHint();
    return;
  }

  const targetRect = target.getBoundingClientRect();
  const hintWidth = element.offsetWidth;
  const hintHeight = element.offsetHeight;
  let left = Math.max(
    12,
    Math.min(window.innerWidth - hintWidth - 12, targetRect.left + targetRect.width / 2 - hintWidth / 2)
  );
  let top = targetRect.top - hintHeight - 30;
  if (top < 12) {
    top = 12;
    left = targetRect.right + 18;
    if (left + hintWidth > window.innerWidth - 12) {
      left = targetRect.left - hintWidth - 18;
    }
    left = Math.max(
      12,
      Math.min(window.innerWidth - hintWidth - 12, left)
    );
  }
  if (top + hintHeight > window.innerHeight - 12) {
    top = targetRect.top - hintHeight - 30;
  }
  top = Math.max(12, Math.min(window.innerHeight - hintHeight - 12, top));
  element.style.left = `${left}px`;
  element.style.top = `${top}px`;

  const hintRect = element.getBoundingClientRect();
  const targetX = targetRect.left + targetRect.width / 2;
  const targetY = targetRect.top + targetRect.height / 2;
  const offsetX = targetX - (hintRect.left + hintRect.width / 2);
  const offsetY = targetY - (hintRect.top + hintRect.height / 2);
  const startX = Math.abs(offsetX) / hintRect.width > Math.abs(offsetY) / hintRect.height
    ? offsetX > 0 ? hintRect.right : hintRect.left
    : Math.max(hintRect.left + 12, Math.min(hintRect.right - 12, targetX));
  const startY = Math.abs(offsetX) / hintRect.width > Math.abs(offsetY) / hintRect.height
    ? Math.max(hintRect.top + 10, Math.min(hintRect.bottom - 10, targetY))
    : offsetY > 0 ? hintRect.bottom : hintRect.top;
  arrow.setAttribute("viewBox", `0 0 ${window.innerWidth} ${window.innerHeight}`);
  arrow.setAttribute("width", String(window.innerWidth));
  arrow.setAttribute("height", String(window.innerHeight));
  arrow.innerHTML = `
    <defs>
      <marker id="portal-feature-hint-arrowhead" markerWidth="9" markerHeight="9" refX="7" refY="4.5" orient="auto">
        <path d="M0,0 L9,4.5 L0,9 Z"></path>
      </marker>
    </defs>
    <line x1="${startX}" y1="${startY}" x2="${targetX}" y2="${targetY}" marker-end="url(#portal-feature-hint-arrowhead)"></line>
  `;
}

function schedulePortalFeatureHintPositionUpdate() {
  if (!activePortalHint || portalHintPositionFrame) return;
  portalHintPositionFrame = window.requestAnimationFrame(() => {
    portalHintPositionFrame = 0;
    updatePortalFeatureHintPosition();
  });
}

function hidePortalFeatureHint() {
  if (!activePortalHint) return;
  const { target, element, arrow } = activePortalHint;
  window.clearTimeout(portalHintHideTimer);
  window.cancelAnimationFrame(portalHintPositionFrame);
  portalHintPositionFrame = 0;
  target.classList.remove("portal-feature-hint-target");
  element.classList.add("is-leaving");
  activePortalHint = null;
  portalHintHideTimer = window.setTimeout(() => {
    element.hidden = true;
    element.classList.remove("is-leaving");
    arrow.replaceChildren();
    portalHintHideTimer = 0;
  }, 240);
}

function portalHintTargetFromEvent(event) {
  const eventTarget = event.target instanceof Element ? event.target : null;
  return eventTarget?.closest(
    ".all-docks-toggle, .featured-story-avatar, .category-story-avatar.has-stories"
  ) ?? null;
}

function showPortalFeatureHint(target) {
  const hintElement = document.querySelector(".portal-feature-hint");
  const arrow = document.querySelector(".portal-feature-hint-arrow");
  if (!hintElement || !arrow || !portalHintTargetIsVisible(target)) return;
  window.clearTimeout(portalHintHideTimer);
  if (activePortalHint && activePortalHint.target !== target) {
    activePortalHint.target.classList.remove("portal-feature-hint-target");
  }

  const isStory = !target.matches(".all-docks-toggle");
  hintElement.textContent = isStory
    ? "Pincha en la foto de perfil para ver su historia."
    : "Oculta el contenido y mapea el comercio.";
  hintElement.hidden = false;
  target.classList.add("portal-feature-hint-target");
  activePortalHint = { target, element: hintElement, arrow };
  updatePortalFeatureHintPosition();
}

function handlePortalFeatureHintPointerOver(event) {
  const target = portalHintTargetFromEvent(event);
  if (!target || (event.relatedTarget instanceof Node && target.contains(event.relatedTarget))) return;
  showPortalFeatureHint(target);
}

function handlePortalFeatureHintPointerOut(event) {
  const target = portalHintTargetFromEvent(event);
  if (
    !target
    || activePortalHint?.target !== target
    || target === document.activeElement
    || (event.relatedTarget instanceof Node && target.contains(event.relatedTarget))
  ) {
    return;
  }
  hidePortalFeatureHint();
}

function handlePortalFeatureHintFocusIn(event) {
  const target = portalHintTargetFromEvent(event);
  if (target) showPortalFeatureHint(target);
}

function handlePortalFeatureHintFocusOut(event) {
  const target = portalHintTargetFromEvent(event);
  if (
    target
    && activePortalHint?.target === target
    && !(event.relatedTarget instanceof Node && target.contains(event.relatedTarget))
  ) {
    hidePortalFeatureHint();
  }
}

function startPortalFeatureHints() {
  const hintElement = document.createElement("div");
  hintElement.className = "portal-feature-hint";
  hintElement.setAttribute("role", "note");
  hintElement.hidden = true;
  const arrow = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  arrow.classList.add("portal-feature-hint-arrow");
  arrow.setAttribute("aria-hidden", "true");
  document.body.append(arrow, hintElement);
  document.addEventListener("pointerover", handlePortalFeatureHintPointerOver);
  document.addEventListener("pointerout", handlePortalFeatureHintPointerOut);
  document.addEventListener("focusin", handlePortalFeatureHintFocusIn);
  document.addEventListener("focusout", handlePortalFeatureHintFocusOut);
  document.addEventListener("pointerdown", hidePortalFeatureHint, { capture: true });
  document.addEventListener("scroll", schedulePortalFeatureHintPositionUpdate, { capture: true, passive: true });
  window.addEventListener("resize", schedulePortalFeatureHintPositionUpdate, { passive: true });
}

function openNewsDetail(newsId) {
  const item = newsItems.find((news) => news.id === newsId);
  if (!item) return;
  newsDialogContent.innerHTML = `
    <button class="dialog-close news-dialog-close" type="button" data-action="close-news" aria-label="Cerrar noticia">×</button>
    ${item.imageUrl ? `<img class="news-dialog-image" src="${escapeHtml(safeUrl(item.imageUrl))}" alt="${escapeHtml(item.title)}" />` : ""}
    <div class="news-dialog-copy">
      <h2 id="news-dialog-title">${escapeHtml(item.title)}</h2>
      ${item.createdAt && Number.isFinite(Date.parse(item.createdAt))
        ? `<time datetime="${escapeHtml(item.createdAt)}">${escapeHtml(formatNewsDate(item.createdAt))}</time>`
        : ""}
      <p class="news-dialog-body">${escapeHtml(item.body)}</p>
      <a class="news-facebook-button" href="${escapeHtml(safeUrl(item.sourceUrl))}" target="_blank" rel="noopener noreferrer" aria-label="Ver noticia completa en Facebook: ${escapeHtml(item.title)}">
        Ver noticia completa <span aria-hidden="true">↗</span>
      </a>
    </div>
  `;
  newsDialog.showModal();
}

function renderBusinessReviewsSection(shop) {
  return `
    <details class="profile-section business-reviews" data-business-reviews="${escapeHtml(shop.id)}">
      <summary class="business-reviews-summary">
        <span class="business-reviews-heading">
          <strong>Comentarios y valoraciones</strong>
          <small>Opiniones de clientes registrados</small>
        </span>
        <span class="business-reviews-summary-rating">
          <strong>★ ${shop.rating.toFixed(1)}</strong>
          <small>${shop.reviewCount} ${shop.reviewCount === 1 ? "opinión" : "opiniones"}</small>
        </span>
      </summary>
      <div class="business-reviews-content">
        <div class="business-review-form-container"><p class="form-help">Abre esta sección para cargar las opiniones.</p></div>
        <div class="business-reviews-list" aria-live="polite"></div>
      </div>
    </details>
  `;
}

function renderBusinessReviewForm(businessId, canReview, ownReview) {
  if (!canReview) {
    return `
      <div class="business-review-sign-in">
        <p>Inicia sesión o crea una cuenta para comentar y valorar este local.</p>
        <div>
          <button class="forgot-password-link" type="button" data-action="login">Ingresar</button>
          <button class="forgot-password-link" type="button" data-action="register">Registrarme</button>
        </div>
      </div>
    `;
  }

  const rating = Number(ownReview?.rating) || 0;
  return `
    <form class="business-review-form" data-business-review-form data-business-id="${escapeHtml(businessId)}">
      <fieldset class="business-review-rating">
        <legend>${ownReview ? "Actualiza tu valoración" : "Valora la atención o calidad"}</legend>
        <div class="business-review-stars" role="group" aria-label="Valoración de 1 a 5 estrellas">
          ${[1, 2, 3, 4, 5].map((value) => `
            <button
              type="button"
              class="${value <= rating ? "is-selected" : ""}"
              data-review-rating="${value}"
              aria-label="${value} ${value === 1 ? "estrella" : "estrellas"}"
              aria-pressed="${value <= rating}"
            >★</button>
          `).join("")}
        </div>
        <input type="hidden" name="rating" value="${rating}" />
      </fieldset>
      <label class="business-review-comment">
        Comentario (opcional)
        <textarea name="comment" maxlength="1000" rows="3" placeholder="Comparte tu experiencia">${escapeHtml(ownReview?.comment || "")}</textarea>
      </label>
      <p class="business-review-error" role="alert"></p>
      <button class="save-map-button" type="submit">${ownReview ? "Actualizar valoración" : "Publicar opinión"}</button>
    </form>
  `;
}

function renderBusinessReviewList(businessId, reviews) {
  if (!reviews.length) {
    return '<p class="business-reviews-empty">Aún no hay opiniones. Sé la primera persona en valorar este local.</p>';
  }
  return reviews.map((review) => {
    const createdAt = new Date(review.createdAt);
    const dateLabel = Number.isNaN(createdAt.getTime())
      ? ""
      : createdAt.toLocaleDateString("es-CL", { dateStyle: "medium" });
    return `
      <article class="business-review">
        <div class="business-review-heading">
          <strong>${escapeHtml(review.reviewerName)}</strong>
          <span class="business-review-stars-static" aria-label="${review.rating} de 5 estrellas">${"★".repeat(review.rating)}${"☆".repeat(5 - review.rating)}</span>
          ${dateLabel ? `<time datetime="${escapeHtml(review.createdAt)}">${escapeHtml(dateLabel)}</time>` : ""}
        </div>
        <p>${review.comment ? escapeHtml(review.comment) : "Solo dejó una valoración."}</p>
        ${review.canDelete ? `<button class="business-review-delete" type="button" data-action="delete-business-review" data-business-id="${escapeHtml(businessId)}" data-review-id="${escapeHtml(review.id)}">Eliminar comentario</button>` : ""}
      </article>
    `;
  }).join("");
}

function applyBusinessReviewSummary(businessId, data) {
  const shop = shops.find((item) => item.id === businessId)
    || featuredShops.find((item) => item.id === businessId);
  if (shop) {
    shop.rating = Number(data.rating) || 0;
    shop.reviewCount = Number(data.reviewCount) || 0;
  }
  document.querySelectorAll("[data-business-reviews]").forEach((section) => {
    if (section.dataset.businessReviews !== businessId) return;
    const summary = section.querySelector(".business-reviews-summary-rating");
    if (summary) {
      summary.innerHTML = `
        <strong>★ ${Number(data.rating).toFixed(1)}</strong>
        <small>${data.reviewCount} ${data.reviewCount === 1 ? "opinión" : "opiniones"}</small>
      `;
    }
    const profileRating = section.closest(".shop-profile")?.querySelector("[data-business-rating]");
    if (profileRating) {
      profileRating.innerHTML = `<span>★</span><strong>${Number(data.rating).toFixed(1)}</strong><small>(${data.reviewCount})</small>`;
    }
  });
}

async function loadBusinessReviewSection(section, force = false) {
  if (!force && (section.dataset.loaded === "true" || section.dataset.loading === "true")) return;
  const businessId = section.dataset.businessReviews;
  const formContainer = section.querySelector(".business-review-form-container");
  const listContainer = section.querySelector(".business-reviews-list");
  if (!businessId || !formContainer || !listContainer) return;
  section.dataset.loading = "true";
  formContainer.innerHTML = '<p class="form-help">Cargando opiniones…</p>';
  try {
    const data = await loadBusinessReviews(businessId);
    applyBusinessReviewSummary(businessId, data);
    formContainer.innerHTML = renderBusinessReviewForm(
      businessId,
      data.canReview,
      data.myReview
    );
    listContainer.innerHTML = renderBusinessReviewList(businessId, data.reviews);
    section.dataset.loaded = "true";
  } catch (error) {
    listContainer.innerHTML = `
      <p class="business-review-error" role="alert">${escapeHtml(error.message)}</p>
      <button class="forgot-password-link" type="button" data-action="retry-business-reviews">Intentar nuevamente</button>
    `;
    section.dataset.loaded = "false";
  } finally {
    delete section.dataset.loading;
  }
}

async function refreshBusinessReviewSections(businessId) {
  const sections = Array.from(document.querySelectorAll("[data-business-reviews]"))
    .filter((section) => section.dataset.businessReviews === businessId);
  sections.forEach((section) => {
    section.dataset.loaded = "false";
  });
  await Promise.all(
    sections.filter((section) => section.open)
      .map((section) => loadBusinessReviewSection(section, true))
  );
}

function invalidateBusinessReviewSections() {
  document.querySelectorAll("[data-business-reviews]").forEach((section) => {
    section.dataset.loaded = "false";
    if (section.open) void loadBusinessReviewSection(section, true);
  });
}

async function submitBusinessReviewForm(form) {
  const formData = new FormData(form);
  const rating = Number(formData.get("rating"));
  const errorElement = form.querySelector(".business-review-error");
  const submitButton = form.querySelector('button[type="submit"]');
  errorElement.textContent = "";
  if (!Number.isInteger(rating) || rating < 1 || rating > 5) {
    errorElement.textContent = "Selecciona entre 1 y 5 estrellas.";
    return;
  }
  submitButton.disabled = true;
  try {
    const result = await submitBusinessReview(form.dataset.businessId, {
      rating,
      comment: formData.get("comment")
    });
    applyBusinessReviewSummary(form.dataset.businessId, result);
    await refreshBusinessReviewSections(form.dataset.businessId);
    showToast(result.notification_sent
      ? "Tu opinión quedó publicada y se avisó al dueño por correo."
      : "Tu opinión quedó publicada, pero no se pudo enviar el aviso por correo.");
  } catch (error) {
    errorElement.textContent = error.message;
  } finally {
    if (submitButton.isConnected) submitButton.disabled = false;
  }
}

async function removeBusinessReview(businessId, reviewId, button) {
  if (!window.confirm("¿Eliminar este comentario del local?")) return;
  button.disabled = true;
  try {
    const result = await deleteBusinessReview(businessId, reviewId);
    applyBusinessReviewSummary(businessId, result);
    await refreshBusinessReviewSections(businessId);
    showToast("El comentario fue eliminado.");
  } catch (error) {
    showToast(error.message);
    button.disabled = false;
  }
}

function showShopGreeting(shop, stage) {
  const removeMascotAfterGreeting = mascotDismissed;
  window.clearTimeout(mascotGreetingHideTimer);
  window.clearTimeout(mascotGreetingRemoveTimer);
  const bubble = document.createElement("aside");
  bubble.className = "mascot-fact mascot-greeting";
  bubble.setAttribute("role", "status");
  bubble.setAttribute("aria-label", `Bienvenida a ${shop.name}`);
  bubble.innerHTML = "<strong>BIENVENIDOS</strong><span data-mascot-greeting-text></span>";
  bubble.querySelector("[data-mascot-greeting-text]").textContent = `Bienvenidos a "${shop.name}".`;
  stage.append(bubble);
  positionMascotFactBubble(stage, bubble);
  playMascotSequence(["wave"], () => setMascotPose("look"));
  mascotGreetingHideTimer = window.setTimeout(() => {
    bubble.classList.add("mascot-greeting-closing");
    mascotGreetingRemoveTimer = window.setTimeout(() => {
      bubble.remove();
      if (removeMascotAfterGreeting) stage.remove();
    }, 240);
  }, MASCOT_GREETING_DISPLAY_MS);
}

function renderShopDetails(shop, inDialog = false) {
  const [longitude, latitude] = shop.coordinates;
  const promotion = shop.promotions?.[0] ?? "Descubre lo que este comercio tiene para ti.";
  const mapsUrl = `https://www.google.com/maps/search/?api=1&query=${latitude},${longitude}`;
  const directionsUrl = `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(`${latitude},${longitude}`)}`;
  const phone = shop.phone || shop.whatsappPhone || "";
  const phoneHref = String(phone).replace(/[^\d+]/g, "");
  const whatsappNumber = String(shop.whatsappPhone || shop.phone || "").replace(/\D/g, "");
  const email = String(shop.email || "");
  const whatsappUrl = whatsappNumber
    ? `https://wa.me/${whatsappNumber}?text=${encodeURIComponent(shop.whatsappMessage || `Hola, vi la publicación de ${shop.name} en Ciudad.`)}`
    : "";
  const socialLabels = { instagram: "Instagram", facebook: "Facebook", website: "Sitio web" };
  const socials = Object.entries(socialLabels)
    .map(([network, label]) => {
      const url = shop.socials?.[network] ? safeUrl(shop.socials[network]) : "";
      const icon = socialIcon(network);
      return url && url !== "#"
        ? `<a class="social-link social-link-${network}" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" aria-label="${label}" title="${label}">${icon}</a>`
        : `<span class="social-link social-link-${network} social-link-static" role="img" aria-label="${label} no configurado" title="${label} no configurado">${icon}</span>`;
    })
    .join("");
  const gallery = shop.photos
    .map((photo, index) => `
      <button class="gallery-photo" type="button" data-photo="${index}" aria-label="Ver foto ${index + 1} de ${escapeHtml(shop.name)}">
        <img src="${escapeHtml(safeUrl(shop.photoThumbnails?.[index] || photo))}" alt="${escapeHtml(`${shop.name}, foto ${index + 1}`)}" loading="lazy" decoding="async" />
      </button>
    `)
    .join("");
  const profileAvatar = `<button class="profile-story-avatar${shop.storyCount ? " has-stories" : ""}${shop.storyCount && !shop.canAddStory ? " is-story-teaser" : ""}${shop.canAddStory ? " can-add-story" : ""}" type="button" data-view-stories="${escapeHtml(shop.id)}" aria-label="${shop.storyCount ? `Ver ${shop.storyCount} ${shop.storyCount === 1 ? "historia" : "historias"} de ${escapeHtml(shop.name)}` : shop.canAddStory ? `¿Agregar historia? Publica una historia en ${escapeHtml(shop.name)}` : `Sin historias activas en ${escapeHtml(shop.name)}`}">${shop.logoImage ? `<img src="${escapeHtml(safeUrl(shop.logoThumbnail || shop.logoImage))}" alt="" />` : escapeHtml(shop.name.slice(0, 1).toUpperCase())}${shop.storyCount ? `<span class="profile-story-avatar-hint">Ver historia</span><span class="profile-story-avatar-count">${shop.storyCount} ${shop.storyCount === 1 ? "historia" : "historias"}</span>` : shop.canAddStory ? '<span class="profile-story-avatar-hint">¿Agregar historia?</span>' : ""}</button>`;

  return `
    <article class="shop-profile ${inDialog ? "shop-profile-modal" : ""}">
      <div class="profile-cover">
        ${shop.coverImage ? `<img src="${escapeHtml(safeUrl(shop.coverImage))}" alt="${escapeHtml(`Portada de ${shop.name}`)}" loading="eager" fetchpriority="high" decoding="async" />` : ""}
        <span class="profile-cover-label">PARRAL · CHILE</span>
        ${profileAvatar}
        <div class="profile-banner"><span>✦</span><strong>${escapeHtml(promotion)}</strong></div>
      </div>
      <div class="profile-content">
        <div class="profile-title">
          <div class="profile-business-heading">
            <div><p class="profile-category">${escapeHtml(shop.category)}</p><h3 ${inDialog ? 'id="dialog-title"' : ""}>${escapeHtml(shop.name)}</h3></div>
          </div>
          <div class="rating" data-business-rating><span>★</span><strong>${shop.rating.toFixed(1)}</strong><small>(${shop.reviewCount})</small></div>
        </div>
        <section class="profile-description-card" aria-label="Sobre este local">
          <p class="profile-description-kicker">SOBRE ESTE LOCAL</p>
          <p class="profile-description">${escapeHtml(shop.description)}</p>
        </section>
        <section class="profile-contact-details" aria-label="Datos de contacto">
          <div><span>Dirección</span><strong>${escapeHtml(shop.address || "No informada")}</strong></div>
          <div><span>Teléfono</span>${phone ? `<a href="tel:${escapeHtml(phoneHref)}">${escapeHtml(phone)}</a>` : "<strong>No informado</strong>"}</div>
          <div><span>Correo</span>${email ? `<a href="mailto:${escapeHtml(encodeURIComponent(email))}">${escapeHtml(email)}</a>` : "<strong>No informado</strong>"}</div>
        </section>
        <div class="profile-actions">
          ${whatsappUrl ? `<a class="whatsapp-button" href="${whatsappUrl}" target="_blank" rel="noopener noreferrer">
            <svg class="whatsapp-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2a9.9 9.9 0 0 0-8.5 15l-1 4 4.1-1.1A10 10 0 1 0 12 2Zm0 18a8 8 0 0 1-4.1-1.1l-.3-.2-2.4.6.6-2.3-.2-.3A8 8 0 1 1 12 20Zm4.4-6c-.2-.1-1.4-.7-1.6-.7s-.4-.1-.5.1-.6.7-.7.8-.3.1-.5 0a6.5 6.5 0 0 1-1.9-1.2 7 7 0 0 1-1.3-1.6c-.1-.2 0-.3.1-.4l.4-.5.2-.3c.1-.1 0-.3 0-.4s-.5-1.3-.7-1.8c-.2-.5-.4-.4-.5-.4h-.5c-.2 0-.4.1-.6.3s-.8.8-.8 1.9.8 2.2.9 2.4a9 9 0 0 0 3.4 3.6c.5.2.9.4 1.2.5.5.2 1 .2 1.4.1.4-.1 1.4-.6 1.6-1.1s.2-1 .2-1.1-.2-.2-.4-.3Z"/></svg>
            <span>Escríbenos por WhatsApp</span><span class="button-arrow" aria-hidden="true">↗</span>
          </a>` : ""}
          <button class="share-button" type="button" data-action="share" aria-label="Compartir local">↗</button>
        </div>
        <div class="profile-socials">
          <div class="socials" aria-label="Redes sociales">${socials}</div>
        </div>
        <section class="profile-section">
          <div class="profile-section-heading"><h4>Galería</h4><span>${shop.photos.length} FOTOS</span></div>
          <div class="photo-gallery">${gallery || '<p class="profile-description">Este local aún no tiene fotos en su galería.</p>'}</div>
        </section>
        <section class="profile-section">
          <div class="profile-section-heading"><div><h4>¿Cómo llegar?</h4><p>${escapeHtml(shop.address)}</p></div><a href="${mapsUrl}" target="_blank" rel="noopener noreferrer">Abrir mapa ↗</a></div>
          <a class="shop-directions-button" href="${directionsUrl}" target="_blank" rel="noopener noreferrer">Iniciar ruta con Google Maps <span aria-hidden="true">↗</span></a>
          <br class="shop-directions-break" />
          ${inDialog ? `<div class="shop-location-map" id="shop-location-map" role="application" aria-label="Mapa satelital de ${escapeHtml(shop.name)}"></div>` : ""}
        </section>
        ${renderBusinessReviewsSection(shop)}
      </div>
    </article>
  `;
}

function renderPanel() {
  const category = categories.find((item) => item.id === state.categoryId);
  app.classList.toggle("has-panel", Boolean(category));
  if (!category) {
    explorePanel.hidden = true;
    explorePanel.replaceChildren();
    return;
  }

  const categoryShops = getCategoryShops(category.id);
  const selectedShop = getSelectedShop();

  if (!selectedShop) {
    const shopOptions = categoryShops
      .map((shop) => `
        <div class="category-business-card">
          <button class="category-business-open" type="button" data-shop="${escapeHtml(shop.id)}" aria-label="Abrir ficha de ${escapeHtml(shop.name)}">
            ${shop.coverImage ? `<img src="${escapeHtml(safeUrl(shop.coverThumbnail || shop.coverImage))}" alt="" loading="lazy" />` : ""}
            <span class="category-business-copy">
              <strong>${escapeHtml(shop.name)}</strong>
              <small>${escapeHtml(shop.category.split("·")[0].trim())} · ★ ${shop.rating.toFixed(1)}</small>
              <small>${escapeHtml(shop.address)}</small>
              ${shop.storyCount ? `<small class="category-story-count"><i aria-hidden="true"></i> Historias (${shop.storyCount})</small>` : ""}
            </span>
            <span class="option-arrow" aria-hidden="true">↗</span>
          </button>
          <button class="category-story-avatar ${shop.storyCount ? "has-stories" : ""}" type="button" data-view-stories="${escapeHtml(shop.id)}" aria-label="${shop.storyCount ? `Ver ${shop.storyCount} historias de ${escapeHtml(shop.name)}` : `Ver historias o agregar una a ${escapeHtml(shop.name)}`}">
            ${shop.logoImage ? `<img src="${escapeHtml(safeUrl(shop.logoThumbnail || shop.logoImage))}" alt="" />` : escapeHtml(shop.name.slice(0, 1).toUpperCase())}
          </button>
        </div>
      `)
      .join("");

    explorePanel.innerHTML = `
      <div class="panel-top">
        <div>
          <p class="eyebrow">CATEGORÍA</p>
          <h2>${escapeHtml(category.name)}</h2>
        </div>
        <button
          class="panel-back panel-close"
          type="button"
          data-action="back-categories"
          aria-label="Cerrar panel de categorías"
          title="Cerrar panel de categorías"
        ><span aria-hidden="true">×</span></button>
      </div>
      <div class="category-business-list">
        <div class="category-business-heading">
          <strong>Locales comerciales</strong>
          <span>${categoryShops.length} ${categoryShops.length === 1 ? "local" : "locales"}</span>
        </div>
        <div class="category-business-grid">
          ${shopOptions || `
            <div class="category-empty">
              <span aria-hidden="true">✦</span>
              <strong>Aún no hay comercios en esta categoría.</strong>
              <p>Cuando se publiquen locales, podrás descubrirlos aquí.</p>
            </div>
          `}
        </div>
      </div>
    `;
    explorePanel.hidden = false;
    return;
  }

  explorePanel.innerHTML = `
    <div class="panel-navigation">
      <button class="panel-back" type="button" data-action="back-category">← Volver a ${escapeHtml(category.name)}</button>
    </div>
    ${renderShopDetails(selectedShop)}
  `;
  explorePanel.hidden = false;
}

function selectCategory(categoryId) {
  window.clearTimeout(categorySelectionTimer);
  categoryOpeningOverlay?.remove();
  categoryOpeningSource?.style.removeProperty("visibility");
  categoryOpeningOverlay = null;
  categoryOpeningSource = null;
  categoryAutoplayPausedUntil = Date.now() + 1200;
  state.categoryId = categoryId;
  state.shopId = null;
  const categoryDock = categoryCarousel.closest(".category-dock");
  categoryDock?.classList.remove("is-transitioning");
  app.classList.remove("has-panel");
  explorePanel.hidden = true;
  explorePanel.replaceChildren();
  setMascotLocation("panel");
  setMascotPose("look");
  playMascotSequence(["think"]);
  renderCategories();
  const selectedCard = Array.from(
    categoryCarousel.querySelectorAll(".category-card:not(.category-card-clone)")
  ).find((card) => card.dataset.category === categoryId);
  if (!selectedCard || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    renderPanel();
    return;
  }
  categoryDock?.classList.add("is-transitioning");
  const bounds = selectedCard.getBoundingClientRect();
  const overlay = document.createElement("div");
  overlay.className = "category-opening-overlay";
  overlay.innerHTML = selectedCard.innerHTML;
  overlay.setAttribute("aria-hidden", "true");
  overlay.style.left = `${bounds.left}px`;
  overlay.style.top = `${bounds.top}px`;
  overlay.style.width = `${bounds.width}px`;
  overlay.style.height = `${bounds.height}px`;
  document.body.append(overlay);
  selectedCard.style.visibility = "hidden";
  categoryOpeningOverlay = overlay;
  categoryOpeningSource = selectedCard;
  requestAnimationFrame(() => overlay.classList.add("is-opening"));
  categorySelectionTimer = window.setTimeout(() => {
    overlay.remove();
    selectedCard.style.removeProperty("visibility");
    categoryOpeningOverlay = null;
    categoryOpeningSource = null;
    categoryDock?.classList.remove("is-transitioning");
    renderPanel();
  }, 300);
}

function selectShop(shopId) {
  const shop = shops.find((item) => item.id === shopId)
    || featuredShops.find((item) => item.id === shopId);
  if (!shop) return;
  if (
    document.body.classList.contains("map-only-mode")
    && !mapCategoryFilter.hidden
    && window.matchMedia("(max-width: 600px)").matches
  ) {
    setMapCategoryFilterCollapsed(false);
  }
  const [longitude, latitude] = shop.coordinates;
  state.categoryId = null;
  state.shopId = null;
  const pageMascot = document.querySelector("#portal-mascot");
  if (pageMascot) pageMascot.hidden = true;
  updateMapView({
    ...mapReference,
    latitude,
    longitude,
    zoom: Math.max(mapReference.zoom, 18)
  });
  renderCategories();
  renderPanel();
  state.shopId = shopId;
  state.photoIndex = 0;
  renderShopDetailDialog();
}

function disposeShopLocationMap() {
  if (!shopLocationMap) return;
  shopLocationMap.remove();
  shopLocationMap = null;
}

async function initializeShopLocationMap(shop, mapElement) {
  const longitude = Number(shop.coordinates[0]);
  const latitude = Number(shop.coordinates[1]);
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) {
    showToast("Este local no tiene coordenadas válidas para mostrar el mapa.");
    return;
  }

  try {
    const leaflet = await loadLeaflet();
    if (!mapElement.isConnected || dialog.dataset.dialogView !== "shop") return;
    disposeShopLocationMap();
    const map = leaflet.map(mapElement, {
      center: [latitude, longitude],
      zoom: 16,
      zoomControl: true,
      scrollWheelZoom: false,
      minZoom: 3,
      maxZoom: 19
    });
    shopLocationMap = map;
    leaflet.tileLayer(SATELLITE_TILE_URL, {
      maxZoom: 19,
      attribution: "Tiles &copy; Esri"
    }).addTo(map);
    leaflet.marker([latitude, longitude], {
      title: shop.name,
      alt: shop.name
    }).addTo(map);
    window.requestAnimationFrame(() => {
      if (shopLocationMap === map) map.invalidateSize();
    });
  } catch (error) {
    console.error("No se pudo cargar el mapa de relieve de la ficha.", error);
    showToast("No se pudo cargar el mapa de relieve de este local. Revisa tu conexión a internet.");
  }
}

function renderShopDetailDialog() {
  const shop = getSelectedShop();
  if (!shop) return;
  disposeShopLocationMap();
  dialog.querySelector("#dialog-mascot")?.remove();
  dialog.classList.remove("admin-dialog");
  dialog.classList.remove("is-lightbox");
  dialog.classList.add("shop-dialog");
  dialog.dataset.dialogView = "shop";
  dialogContent.innerHTML = `
    <div class="shop-detail-shell">
      <button class="shop-detail-close" type="button" data-action="close-dialog" aria-label="Cerrar ficha">×</button>
      ${renderShopDetails(shop, true)}
    </div>
  `;
  const mascotStage = document.createElement("div");
  mascotStage.className = "mascot-stage mascot-stage-shop";
  mascotStage.id = "dialog-mascot";
  mascotStage.innerHTML = renderMascotCharacter();
  dialog.append(mascotStage);
  if (!dialog.open) dialog.showModal();
  showShopGreeting(shop, mascotStage);
  const mapElement = dialogContent.querySelector("#shop-location-map");
  if (mapElement) void initializeShopLocationMap(shop, mapElement);
}

function closeShopDialogWithFade() {
  if (!dialog.open || !dialog.classList.contains("shop-dialog")) {
    dialog.close();
    return;
  }
  if (dialog.classList.contains("is-closing")) return;

  dialog.classList.add("is-closing");
  const handleAnimationEnd = (event) => {
    if (event.target !== dialog || event.animationName !== "shop-dialog-fade-out") return;
    dialog.removeEventListener("animationend", handleAnimationEnd);
    dialog.close();
  };
  dialog.addEventListener("animationend", handleAnimationEnd);
}

async function beginGoogleOAuth(mode) {
  const form = dialogContent.querySelector(
    mode === "register" ? "#publisher-registration-form" : "#local-login-form"
  );
  const button = form?.querySelector(`[data-action="google-${mode}"]`);
  const errorElement = form?.querySelector('[role="alert"]');
  if (!form || !button || !errorElement) return;

  if (mode === "register") {
    const invalidField = Array.from(form.elements).find((field) =>
      field.name !== "password"
      && field.willValidate
      && !field.checkValidity()
    );
    if (invalidField) {
      invalidField.reportValidity();
      return;
    }
  }

  button.disabled = true;
  errorElement.textContent = "";
  try {
    const values = Object.fromEntries(new FormData(form).entries());
    delete values.password;
    delete values.email;
    const { authorization_url: authorizationUrl } = await startGoogleOAuth(
      mode,
      mode === "register" ? values : {}
    );
    if (typeof authorizationUrl !== "string" || !authorizationUrl.startsWith("https://accounts.google.com/")) {
      throw new Error("Google no entregó una dirección de autenticación válida.");
    }
    window.location.assign(authorizationUrl);
  } catch (error) {
    errorElement.textContent = error.message;
    if (button.isConnected) button.disabled = false;
  }
}

function updateCategoryPreview() {
  const form = document.querySelector("#local-category-form");
  if (!form) return;
  const name = form.elements.namedItem("name").value.trim();
  const eyebrow = form.elements.namedItem("eyebrow").value.trim();
  const namePreview = form.querySelector("#category-preview-name");
  const eyebrowPreview = form.querySelector("#category-preview-eyebrow");
  const imagePreview = form.querySelector("#category-preview-image");
  const imageFile = form.elements.namedItem("image").files[0];
  namePreview.textContent = name || "Nombre de categoría";
  eyebrowPreview.textContent = eyebrow || "TU CATEGORÍA";
  if (!imageFile) {
    if (imagePreview.dataset.previewUrl) URL.revokeObjectURL(imagePreview.dataset.previewUrl);
    delete imagePreview.dataset.previewUrl;
    delete imagePreview.dataset.fileKey;
    imagePreview.removeAttribute("src");
    imagePreview.hidden = true;
    return;
  }
  const fileKey = `${imageFile.name}:${imageFile.size}:${imageFile.lastModified}`;
  if (imagePreview.dataset.fileKey !== fileKey) {
    if (imagePreview.dataset.previewUrl) URL.revokeObjectURL(imagePreview.dataset.previewUrl);
    imagePreview.dataset.previewUrl = URL.createObjectURL(imageFile);
    imagePreview.dataset.fileKey = fileKey;
    imagePreview.src = imagePreview.dataset.previewUrl;
  }
  imagePreview.hidden = false;
  imagePreview.onerror = () => { imagePreview.hidden = true; };
}

async function openAdminPanel() {
  try {
    const user = await getCurrentUser();
    if (!user) {
      currentUser = null;
      renderTopbarSession();
      renderAccountDialog("admin-login");
      return;
    }

    currentUser = user;
    renderTopbarSession();
    invalidateBusinessReviewSections();

    if (user.roles.includes("admin")) {
      adminSummary = await loadAdminSummary();
      renderAccountDialog("admin", adminSummary);
      await renderAdminSection("categories");
      return;
    }

    if (user.roles.includes("publisher")) {
      clientAccount = await loadPublisherAccount();
      clientPublicationEditId = "";
      clientPublicationFormOpen = false;
      renderAccountDialog("client-account", clientAccount);
      setPublicationPhotos([]);
      if (document.querySelector("#publication-map-picker")) {
        await initializePublicationLocationPicker();
      }
      return;
    }

    renderAccountDialog("access-denied");
  } catch (error) {
    renderAccountDialog("admin-error", error.message);
  }
}

function renderTopbarSession() {
  if (!topbar || !topActions || !topbarSessionUser || !topbarSessionName) return;
  const restoreButton = mascotRestoreButton;
  const roles = currentUser?.roles || [];
  if (!currentUser) {
    topbar.classList.remove("has-session");
    topbarSessionUser.hidden = true;
    topbarSessionName.textContent = "";
    topActions.innerHTML = '<button class="login-button" type="button" data-action="login" aria-label="Ingresar a la plataforma" title="Acceso para administradores y clientes">Ingresar <span aria-hidden="true">↗</span></button>';
    if (restoreButton) topActions.append(restoreButton);
    return;
  }

  const isAdmin = roles.includes("admin");
  const isPublisher = roles.includes("publisher");
  const name = isAdmin ? "Administrador" : currentUser.full_name || currentUser.email;
  const action = isAdmin ? "open-admin-panel" : isPublisher ? "open-publisher-publications" : "";
  const actionLabel = isAdmin ? "Panel" : "Publicaciones";
  topbar.classList.add("has-session");
  topbarSessionUser.hidden = false;
  topbarSessionName.textContent = name;
  topActions.innerHTML = `${action ? `<button class="login-button" type="button" data-action="${action}">${actionLabel}</button>` : ""}<button class="login-button" type="button" data-action="logout">Cerrar sesión</button>`;
  if (restoreButton) topActions.append(restoreButton);
}

async function initializeTopbarSession() {
  try {
    currentUser = await getCurrentUser();
    renderTopbarSession();
  } catch (error) {
    showToast(`No se pudo verificar la sesión: ${error.message}`);
  }
}

async function openPublisherPublications() {
  await openAdminPanel();
  if (!currentUser?.roles.includes("publisher")) return;
  requestAnimationFrame(() => {
    dialogContent.querySelector(".client-publications")?.scrollIntoView({
      behavior: "smooth",
      block: "start"
    });
  });
}

function formatAdminDate(value) {
  if (!value) return "Sin fecha";
  const date = /^\d{4}-\d{2}-\d{2}$/.test(value)
    ? new Date(`${value}T12:00:00`)
    : new Date(value.replace(" ", "T"));
  return Number.isNaN(date.getTime())
    ? "Sin fecha"
    : new Intl.DateTimeFormat("es-CL", { dateStyle: "medium" }).format(date);
}

function getLocalDateInputValue() {
  const today = new Date();
  return [
    today.getFullYear(),
    String(today.getMonth() + 1).padStart(2, "0"),
    String(today.getDate()).padStart(2, "0")
  ].join("-");
}

function renderCategoryAdminSection() {
  const categoryCards = categories.length
    ? categories.map((category) => `
        <article class="admin-category-card">
          ${category.image ? `<img src="${escapeHtml(safeUrl(category.imageThumbnail || category.image))}" alt="" loading="lazy" />` : ""}
          <div><small>${escapeHtml(category.eyebrow || "CATEGORÍA")} · ${category.showInExplore === false ? "MENÚ SUPERIOR" : "EXPLORA"}</small><strong>${escapeHtml(category.name)}</strong></div>
        </article>
      `).join("")
    : '<div class="admin-empty-state"><span>✦</span><strong>Empieza por tu primera categoría</strong><small>La imagen y el nombre aparecerán en el carrusel público.</small></div>';

  const form = adminCreateMode.categories ? `
      <form class="local-category-form admin-form-card" id="local-category-form">
        <h4>Nueva categoría</h4>
        <label>Nombre<input name="name" type="text" maxlength="80" placeholder="Ej. Gastronomía" required /></label>
        <label>Texto secundario<input name="eyebrow" type="text" maxlength="80" placeholder="Ej. SABORES LOCALES" /></label>
        <label>Imagen de portada<input name="image" type="file" accept="image/jpeg,image/png,image/webp" required /></label>
        <p class="form-help">JPG, PNG o WebP · máximo 10 MB. Se guardará en el almacenamiento local.</p>
        <div class="category-preview" aria-label="Vista previa de la tarjeta">
          <img id="category-preview-image" alt="" hidden />
          <span class="category-preview-shade"></span>
          <span class="category-preview-copy">
            <small id="category-preview-eyebrow">TU CATEGORÍA</small>
            <strong id="category-preview-name">Nombre de categoría</strong>
          </span>
          <span class="category-preview-label">VISTA PREVIA</span>
        </div>
        <p class="login-error" id="category-form-error" role="alert"></p>
        <button class="save-map-button" type="submit">Agregar categoría <span aria-hidden="true">↗</span></button>
      </form>
  ` : "";
  return `
    <div class="admin-section-heading"><div><p class="eyebrow">ORGANIZA EL DIRECTORIO</p><h3>Categorías</h3><p>Diseña las tarjetas que organizan los locales de la ciudad.</p></div><div class="admin-section-actions"><span class="admin-section-count">${categories.filter((category) => category.showInExplore !== false).length} en Explora</span><button type="button" class="admin-create-button" data-toggle-admin-create="categories">${adminCreateMode.categories ? "Cancelar" : "+ Nueva categoría"}</button></div></div>
    ${form ? `<div class="admin-module-grid">${form}<div class="admin-category-list"><h4>En el carrusel</h4><div class="admin-category-grid">${categoryCards}</div></div></div>` : `<div class="admin-category-list"><h4>Listado de categorías</h4><div class="admin-category-grid">${categoryCards}</div></div>`}
  `;
}

function renderPublicationEditorFields(publication = null, { allowIncomplete = false } = {}) {
  const selectedCategory = publication?.category_id || publication?.categoryId || "";
  const latitude = publication?.latitude ?? publication?.coordinates?.[1] ?? "";
  const longitude = publication?.longitude ?? publication?.coordinates?.[0] ?? "";
  const logoUrl = publication?.logoImage || publication?.logo_url || "";
  const coverImage = publication?.coverImage || publication?.cover_image_url || "";
  const socials = publication?.socials || {};
  const categoryOptions = categories.map((category) => `
    <option value="${escapeHtml(category.id)}" ${category.id === selectedCategory ? "selected" : ""}>${escapeHtml(category.name)}</option>
  `).join("");
  return `
    <section class="publication-editor-section publication-basics-section">
      <header><h5>Datos del local</h5><p>Información general, desde la categoría hasta la dirección.</p></header>
      <div class="publication-basics-grid">
        <label>Nombre del local<input name="name" type="text" maxlength="120" placeholder="Nombre comercial" value="${escapeHtml(publication?.name || "")}" required /></label>
        <label>Categoría<select name="category_id" required ${categories.length ? "" : "disabled"}>
          <option value="" ${selectedCategory ? "" : "selected"} disabled>Selecciona una categoría</option>
          ${categoryOptions}
        </select></label>
        <label>Teléfono de contacto<input name="phone" type="tel" maxlength="40" placeholder="+56 9 ..." value="${escapeHtml(publication?.phone || "")}" /></label>
        <label>Correo electrónico<input name="email" type="email" maxlength="254" placeholder="contacto@local.cl" value="${escapeHtml(publication?.email || "")}" /></label>
        <label>WhatsApp<input name="whatsapp_phone" type="tel" maxlength="40" placeholder="+56 9 ... (opcional)" value="${escapeHtml(publication?.whatsappPhone || publication?.whatsapp_phone || "")}" /></label>
        <label class="publication-description-field">Descripción<textarea name="description" maxlength="2000" rows="3" placeholder="Describe el local y sus servicios">${escapeHtml(publication?.description || "")}</textarea></label>
        <label>Dirección<input name="address" type="text" maxlength="255" placeholder="Calle, número y comuna" value="${escapeHtml(publication?.address || "")}" /></label>
      </div>
    </section>
    <section class="publication-editor-section publication-profile-photo-field">
      <header><h5>Foto de perfil</h5><p>Se mostrará en el círculo de perfil y de historias.</p></header>
      <input name="logo_url" type="hidden" value="${escapeHtml(logoUrl)}" />
      <label for="publication-profile-image">Selecciona una foto<input id="publication-profile-image" name="profile_image" type="file" accept="image/jpeg,image/png,image/webp" /></label>
      <div class="publication-profile-preview" id="publication-profile-preview">
        ${logoUrl ? `<img src="${escapeHtml(safeUrl(logoUrl))}" alt="Foto de perfil del local" /><button type="button" data-remove-publication-profile aria-label="Quitar foto de perfil">×</button>` : "<span>La foto aparecerá dentro del círculo del perfil.</span>"}
      </div>
      <div class="publication-profile-crop-controls" id="publication-profile-crop-controls" hidden>
        <label>Acercar <input type="range" min="1" max="3" step="0.05" value="1" data-profile-crop="zoom" /></label>
        <label>Encuadre horizontal <input type="range" min="0" max="100" step="1" value="50" data-profile-crop="horizontal" /></label>
        <label>Encuadre vertical <input type="range" min="0" max="100" step="1" value="50" data-profile-crop="vertical" /></label>
      </div>
    </section>
    <section class="publication-editor-section publication-cover-field">
      <header><h5>Foto de portada</h5><p>Una sola imagen rectangular, detrás de la foto de perfil.</p></header>
      <label for="publication-cover-image">Selecciona una imagen<input id="publication-cover-image" name="cover_image" type="file" accept="image/gif,image/jpeg,image/png,image/webp" ${coverImage || allowIncomplete ? "" : "required"} /></label>
      <input name="cover_image_url" type="hidden" value="${escapeHtml(coverImage)}" />
      <p class="form-help">GIF, JPG, PNG o WebP · máximo 10 MB. La imagen se ajustará al rectángulo de portada.</p>
      ${allowIncomplete ? '<p class="form-help">Puedes agregar la portada después; es obligatoria antes de publicar.</p>' : ""}
      <div class="publication-cover-preview" id="publication-cover-preview">
        ${coverImage ? `<div class="publication-cover-preview-image"><img src="${escapeHtml(safeUrl(coverImage))}" alt="Portada actual de la publicación" /><button type="button" data-remove-publication-cover aria-label="Quitar imagen de portada">×</button></div>` : '<span>La vista previa de la portada aparecerá aquí.</span>'}
      </div>
    </section>
    <section class="publication-editor-section publication-gallery-field">
      <div class="publication-gallery-heading"><strong>Galería de imágenes</strong><span id="publication-image-count">0 / 10 fotos</span></div>
      <label for="publication-images">Selecciona hasta 10 fotos<input id="publication-images" type="file" accept="image/jpeg,image/png,image/webp" multiple /></label>
      <p class="form-help">La galería se muestra por separado de la portada. JPG, PNG o WebP · máximo 10 MB por foto.</p>
      <div class="publication-image-preview" id="publication-image-preview"></div>
    </section>
    <section class="publication-editor-section publication-social-fields">
      <header><h5>Redes sociales</h5><p>Agrega los enlaces públicos del local.</p></header>
      <label>Instagram<input name="instagram" type="url" maxlength="2048" placeholder="https://instagram.com/..." value="${escapeHtml(socials.instagram || "")}" /></label>
      <label>Facebook<input name="facebook" type="url" maxlength="2048" placeholder="https://facebook.com/..." value="${escapeHtml(socials.facebook || "")}" /></label>
      <label>Sitio web (opcional)<input name="website" type="url" maxlength="2048" placeholder="https://..." value="${escapeHtml(socials.website || "")}" /></label>
    </section>
    <section class="publication-editor-section publication-location-fields">
      <header><h5>Mapa</h5><p>${allowIncomplete ? "Puedes elegir la ubicación ahora o completarla antes de publicar." : "Haz clic en el mapa o arrastra el marcador para elegir la ubicación."}</p></header>
      <div class="map-picker" id="publication-map-picker" aria-label="Mapa satelital para seleccionar la ubicación del local"></div>
      <p class="map-picker-status" id="publication-map-status" role="status"></p>
      <div class="map-coordinate-fields">
        <label>Latitud<input id="publication-latitude" name="latitude" type="number" step="any" min="-90" max="90" value="${escapeHtml(latitude)}" ${allowIncomplete ? "" : "required"} /></label>
        <label>Longitud<input id="publication-longitude" name="longitude" type="number" step="any" min="-180" max="180" value="${escapeHtml(longitude)}" ${allowIncomplete ? "" : "required"} /></label>
      </div>
    </section>
  `;
}

function renderAdminPublicationEditForm(publication) {
  return `
    <form class="admin-form-card admin-publication-form publication-edit-form" data-admin-publication-edit="${escapeHtml(publication.id)}" novalidate>
      <h4>Editar ficha de ${escapeHtml(publication.name)}</h4>
      ${renderPublicationEditorFields(publication, { allowIncomplete: publication.status === "draft" })}
      <p class="login-error publication-form-error" role="alert"></p>
      <div class="publication-form-actions">
        <button class="save-map-button publication-submit" type="submit">Guardar cambios</button>
        <button class="record-action" type="button" data-cancel-publication-edit>Cancelar y limpiar</button>
      </div>
    </form>
  `;
}

function renderPlanFeaturedChoices(plans, {
  selectedPlanId = "",
  featuredSlots = 0,
  featuredUnitPrice = 0,
  planLabel = "Plan mensual"
} = {}) {
  const currency = new Intl.NumberFormat("es-CL", {
    style: "currency",
    currency: "CLP",
    maximumFractionDigits: 0
  });
  const selectedPlan = plans.find((plan) => plan.id === selectedPlanId);
  const maxFeaturedSlots = selectedPlan?.max_businesses || 0;
  const planOptions = plans.map((plan) => `
    <option value="${escapeHtml(plan.id)}" data-max-businesses="${plan.max_businesses}"
      data-plan-amount="${plan.amount_clp}" ${plan.id === selectedPlanId ? "selected" : ""}>
      ${escapeHtml(plan.name)} · ${currency.format(plan.amount_clp)} / mes
    </option>
  `).join("");
  const slotOptions = Array.from({ length: maxFeaturedSlots + 1 }, (_, index) => `
    <option value="${index}" ${index === featuredSlots ? "selected" : ""}>
      ${index === 0 ? "Sin destacados" : `${index} publicación${index === 1 ? "" : "es"}`}
    </option>
  `).join("");
  const total = (selectedPlan?.amount_clp || 0) + featuredSlots * featuredUnitPrice;

  return `
    <label>${planLabel}<select name="plan_id" data-plan-selector required ${plans.length ? "" : "disabled"}>
      <option value="" ${selectedPlan ? "" : "selected"} disabled>Selecciona un plan</option>
      ${planOptions}
    </select></label>
    <label>Publicaciones en Destacados<select name="featured_slots" data-featured-slot-selector
      ${selectedPlan ? "" : "disabled"}>
      ${slotOptions}
    </select></label>
    ${plans.length ? `<p class="form-help">Destacar es opcional: ${currency.format(featuredUnitPrice)} al mes por publicación.</p>` : ""}
    <p class="form-help" data-plan-quote data-featured-unit-price="${featuredUnitPrice}">
      ${selectedPlan
        ? `Total mensual: ${currency.format(total)} (plan + ${featuredSlots} publicación${featuredSlots === 1 ? "" : "es"} destacada${featuredSlots === 1 ? "" : "s"}).`
        : "Selecciona un plan para calcular el total mensual."}
    </p>
  `;
}

function updatePlanFeaturedQuote(form) {
  const planSelect = form.querySelector("[data-plan-selector]");
  const slotsSelect = form.querySelector("[data-featured-slot-selector]");
  const quote = form.querySelector("[data-plan-quote]");
  if (!planSelect || !slotsSelect || !quote) return;

  const selectedPlan = planSelect.selectedOptions[0];
  if (!selectedPlan?.value) {
    slotsSelect.disabled = true;
    quote.textContent = "Selecciona un plan para calcular el total mensual.";
    return;
  }

  const maximum = Number(selectedPlan.dataset.maxBusinesses);
  const currentSlots = Math.min(Number(slotsSelect.value) || 0, maximum);
  slotsSelect.innerHTML = Array.from({ length: maximum + 1 }, (_, index) => `
    <option value="${index}" ${index === currentSlots ? "selected" : ""}>
      ${index === 0 ? "Sin destacados" : `${index} publicación${index === 1 ? "" : "es"}`}
    </option>
  `).join("");
  slotsSelect.disabled = false;

  const unitPrice = Number(quote.dataset.featuredUnitPrice);
  const total = Number(selectedPlan.dataset.planAmount) + currentSlots * unitPrice;
  const currency = new Intl.NumberFormat("es-CL", {
    style: "currency",
    currency: "CLP",
    maximumFractionDigits: 0
  });
  quote.textContent = `Total mensual: ${currency.format(total)} (plan + ${currentSlots} publicación${currentSlots === 1 ? "" : "es"} destacada${currentSlots === 1 ? "" : "s"}).`;
}

function renderPublicationSection(publications, clients, selectedOwnerId = "") {
  const freeMode = siteMode === "free";
  const statusLabels = {
    draft: "Borrador",
    pending_review: "Pendiente de revisión",
    active: "Publicada",
    suspended: "Pausada",
    archived: "Archivada"
  };
  const content = publications.length
    ? publications.map((publication) => `
        <article class="admin-record">
          <div class="admin-record-main"><span class="admin-record-avatar">${escapeHtml(publication.name.slice(0, 1).toUpperCase())}</span><div><strong>${escapeHtml(publication.name)}</strong><small>${escapeHtml(publication.category)} · ${escapeHtml(publication.owner_name || publication.owner_email || "Sin propietario")}</small></div></div>
          <div class="admin-record-meta">
            <span class="status-pill status-${escapeHtml(publication.status)}">${escapeHtml(statusLabels[publication.status] || publication.status)}</span>
            <span class="status-pill ${publication.owner_is_paid ? "status-active" : "status-draft"}">${freeMode ? "Cuenta gratuita" : publication.owner_is_paid ? "Pago aprobado" : "Pago pendiente"}</span>
            <small>${escapeHtml(formatAdminDate(publication.updated_at))}</small>
            <details class="publication-details">
              <summary>Ver ficha completa</summary>
              <p>${escapeHtml(publication.description || "Sin descripción.")}</p>
              <small>${escapeHtml(publication.address || "Sin dirección")} · ${escapeHtml(publication.phone || "Sin teléfono")}</small>
              <small>${publication.photos.length} fotos · ${escapeHtml(Object.keys(publication.socials).join(", ") || "Sin redes sociales")}</small>
              ${publication.whatsapp_phone ? `<small>WhatsApp: ${escapeHtml(publication.whatsapp_phone)}</small>` : ""}
              <small>${publication.latitude === null || publication.longitude === null ? "Ubicación pendiente" : `Latitud ${publication.latitude}, longitud ${publication.longitude}`}</small>
            </details>
          </div>
          <div class="admin-record-actions">
            ${publication.status === "active" || publication.featured_by_admin ? `<button type="button" class="record-action" data-toggle-admin-featured="${escapeHtml(publication.id)}" data-featured="${publication.featured_by_admin}" aria-pressed="${publication.featured_by_admin}" title="${publication.featured_by_admin ? "Quitar de Destacados" : "Destacar publicación"}">${publication.featured_by_admin ? "Quitar destacado" : "Destacar"}</button>` : ""}
            ${publication.status !== "active" ? `<button type="button" class="record-action approve-action" data-publication-id="${escapeHtml(publication.id)}" data-publication-status="active" ${publication.owner_is_paid ? "" : 'disabled title="Registra un pago vigente antes de publicar"'}>Publicar</button>` : ""}
            ${publication.status !== "suspended" && publication.status !== "archived" ? `<button type="button" class="record-action" data-publication-id="${escapeHtml(publication.id)}" data-publication-status="suspended">Pausar</button>` : ""}
            ${publication.status !== "archived" ? `<button type="button" class="record-action" data-edit-publication="${escapeHtml(publication.id)}">Editar</button>` : ""}<button type="button" class="record-action delete-action" data-delete-publication="${escapeHtml(publication.id)}">Eliminar</button>
          </div>
        </article>
      `).join("")
    : '<div class="admin-empty-state"><span>◷</span><strong>No hay publicaciones para revisar</strong><small>Las fichas comerciales enviadas aparecerán aquí.</small></div>';
  const ownerOptions = clients.map((client) => `
    <option value="${escapeHtml(client.id)}" data-business-count="${client.business_count}" data-business-limit="${freeMode ? 1 : client.max_businesses}" data-is-admin="${client.is_admin}" ${client.id === selectedOwnerId ? "selected" : ""}>${escapeHtml(client.full_name)} · ${escapeHtml(client.email)}</option>
  `).join("");
  const selectedOwner = clients.find((client) => client.id === selectedOwnerId);
  const canCreate = clients.length > 0
    && categories.length > 0
    && (!selectedOwner || selectedOwner.is_admin
      || selectedOwner.business_count < (freeMode ? 1 : selectedOwner.max_businesses));
  const editForm = adminPublicationEditId
    ? publications.find((publication) => publication.id === adminPublicationEditId)
    : null;
  const publicationForm = editForm
    ? renderAdminPublicationEditForm(editForm)
    : adminCreateMode.publications
      ? `<form class="admin-form-card admin-publication-form" id="admin-publication-form" novalidate>
      <h4>Nueva ficha comercial</h4>
      <label>Cliente propietario<select name="owner_id" required ${clients.length ? "" : "disabled"}>
        <option value="" ${selectedOwnerId ? "" : "selected"} disabled>Selecciona un cliente</option>
        ${ownerOptions}
      </select></label>
      <p class="form-help">Toda ficha debe quedar asociada al cliente dueño. Para contenido institucional, elige Administrador.</p>
      ${renderPublicationEditorFields(null, { allowIncomplete: true })}
      ${clients.length ? "" : '<p class="login-error publication-form-notice" role="alert">Primero crea un cliente en la sección Clientes.</p>'}
      ${categories.length ? "" : '<p class="login-error publication-form-notice" role="alert">Crea una categoría antes de crear una ficha.</p>'}
      ${selectedOwner && !selectedOwner.is_admin && selectedOwner.business_count >= (freeMode ? 1 : selectedOwner.max_businesses) ? `<p class="login-error publication-form-notice" role="alert">El cliente alcanzó el límite ${freeMode ? "gratuito" : "de publicaciones de su plan"}.</p>` : ""}
      <p class="login-error publication-form-error" id="publication-form-error" role="alert"></p>
      <button class="save-map-button publication-submit" type="submit" ${canCreate ? "" : "disabled"}>Guardar ficha como borrador <span aria-hidden="true">↗</span></button>
    </form>`
      : "";
  return `
    <div class="admin-section-heading"><div><p class="eyebrow">FICHAS DE COMERCIOS</p><h3>Publicaciones</h3><p>Crea fichas para clientes existentes y controla cuándo se publican.</p></div><div class="admin-section-actions"><span class="admin-section-count">${publications.length} registros</span><button type="button" class="admin-create-button" data-toggle-admin-create="publications">${adminCreateMode.publications ? "Cancelar" : "+ Nueva publicación"}</button></div></div>
    ${publicationForm}
    <h4 class="admin-list-heading">Listado de publicaciones</h4>
    <div class="admin-record-list">${content}</div>
  `;
}

function renderClientSection(clients, plans) {
  const freeMode = siteMode === "free";
  const currency = new Intl.NumberFormat("es-CL", {
    style: "currency",
    currency: "CLP",
    maximumFractionDigits: 0
  });
  const content = clients.length
    ? clients.map((client) => `
        <article class="admin-record client-record">
          <div class="admin-record-main"><span class="admin-record-avatar">${escapeHtml(client.full_name.slice(0, 1).toUpperCase())}</span><div><strong>${escapeHtml(client.full_name)}</strong><small>${escapeHtml(client.email)}${client.phone ? ` · ${escapeHtml(client.phone)}` : ""}${client.address ? ` · ${escapeHtml(client.address)}` : ""}</small></div></div>
          <div class="admin-record-meta">
            <span>${client.is_admin ? `${client.business_count} publicaciones propias` : `${client.business_count} de ${freeMode ? 1 : client.max_businesses} publicaciones usadas`}</span>
            <small>${client.is_admin
              ? "Cuenta propietaria interna para publicaciones de Administración"
              : freeMode
                ? "Modo Gratuito · sin planes ni cobros"
                : client.plan_name
                ? `Plan ${escapeHtml(client.plan_name)} · hasta ${client.max_businesses} publicaciones · ${currency.format(client.amount_clp)} base${client.featured_slots ? ` + ${client.featured_slots} destacado${client.featured_slots === 1 ? "" : "s"} (${currency.format(client.featured_unit_price_clp || 0)} c/u)` : ""} · total ${currency.format(client.amount_clp + (client.featured_slots || 0) * (client.featured_unit_price_clp || 0))} / mes`
                : "Sin plan asignado"}</small>
            ${client.is_admin ? '<span class="status-pill status-active">Cliente Administrador</span>' : `<span class="status-pill ${freeMode || client.is_paid ? "status-active" : "status-draft"}">${freeMode ? "Gratuito" : client.is_paid ? "Plan vigente" : client.expires_on ? "Plan vencido" : "Pago pendiente"}</span>`}
            ${client.is_admin || freeMode ? "" : `<small>${client.expires_on ? `Vence ${escapeHtml(formatAdminDate(client.expires_on))}` : "Sin fecha de vencimiento"}</small>`}
            <small>Cliente desde ${escapeHtml(formatAdminDate(client.created_at))}</small>
          </div>
          <div class="admin-record-actions">
            <button type="button" class="record-action" data-create-publication="${escapeHtml(client.id)}" ${!client.is_admin && client.business_count >= (freeMode ? 1 : client.max_businesses) ? `disabled title="El cliente alcanzó el límite ${freeMode ? "gratuito" : "de su plan"}"` : ""}>Crear ficha</button>
            ${client.is_admin ? "" : `<button type="button" class="record-action delete-action" data-delete-client="${escapeHtml(client.id)}">Eliminar cuenta</button>`}
            ${client.is_admin || freeMode ? "" : `<details class="admin-inline-editor">
              <summary>Editar</summary>
              <form class="admin-form-card admin-client-edit-form" data-admin-client-edit="${escapeHtml(client.id)}">
                <label>Nombre completo<input name="full_name" type="text" maxlength="120" value="${escapeHtml(client.full_name)}" required /></label>
                <label>Correo electrónico<input name="email" type="email" maxlength="254" value="${escapeHtml(client.email)}" required /></label>
                <label>Teléfono<input name="phone" type="tel" maxlength="40" value="${escapeHtml(client.phone)}" /></label>
                <label>Dirección<input name="address" type="text" maxlength="255" value="${escapeHtml(client.address || "")}" /></label>
                <label>Plan<select name="plan_id" required>${plans.map((plan) => `<option value="${escapeHtml(plan.id)}" ${plan.id === client.plan_id ? "selected" : ""}>${escapeHtml(plan.name)}</option>`).join("")}</select></label>
                <label>Medio de pago habitual<select name="payment_method" required>
                  <option value="virtual" ${client.payment_method === "virtual" ? "selected" : ""}>Virtual</option>
                  <option value="cash" ${client.payment_method === "cash" ? "selected" : ""}>Efectivo</option>
                </select></label>
                <p class="login-error" role="alert"></p>
                <button class="save-map-button" type="submit">Guardar datos</button>
              </form>
            </details>
            <details class="admin-inline-editor">
              <summary>Registrar pago</summary>
              <form class="admin-form-card admin-client-payment-form" data-admin-client-payment="${escapeHtml(client.id)}">
                <p class="form-help">Registra solo pagos ya recibidos. El período mensual comienza en esta fecha.</p>
                <label>Fecha de pago<input name="paid_at" type="date" max="${getLocalDateInputValue()}" required /></label>
                <label>Medio de pago habitual<select name="payment_method" required>
                  <option value="virtual">Transferencia / virtual</option>
                  <option value="cash">Efectivo</option>
                </select></label>
                <p class="login-error" role="alert"></p>
                <button class="save-map-button" type="submit" ${client.plan_id ? "" : "disabled"}>Confirmar pago recibido</button>
              </form>
            </details>
            `}
          </div>
        </article>
      `).join("")
    : '<div class="admin-empty-state"><span>♙</span><strong>Aún no hay clientes comerciales</strong><small>Agrega al primer dueño de local para comenzar.</small></div>';
  const clientForm = adminCreateMode.clients ? `
      <form class="local-client-form admin-form-card" id="local-client-form">
        <h4>Agregar cliente comercial</h4>
        <label>Nombre completo<input name="full_name" type="text" maxlength="120" placeholder="Nombre del propietario" required /></label>
        <label>Correo electrónico<input name="email" type="email" maxlength="254" placeholder="nombre@correo.cl" required /></label>
        <label>Teléfono<input name="phone" type="tel" maxlength="40" placeholder="+56 9 ..." /></label>
        <label>Dirección<input name="address" type="text" maxlength="255" placeholder="Calle, número y comuna" /></label>
        ${freeMode
          ? '<input type="hidden" name="plan_id" value="" /><input type="hidden" name="featured_slots" value="0" /><p class="form-help">Modo Gratuito · máximo 1 publicación · no se asignan planes ni cobros.</p>'
          : `${renderPlanFeaturedChoices(plans, { featuredUnitPrice: featuredPricePerPublication })}
        <label>Medio de pago<select name="payment_method" required>
          <option value="virtual">Virtual</option>
          <option value="cash">Efectivo</option>
        </select></label>`}
        <label>Contraseña inicial<input name="password" type="password" minlength="${PASSWORD_MIN_LENGTH}" maxlength="${PASSWORD_MAX_LENGTH}" autocomplete="new-password" placeholder="12 a 128 caracteres" required /></label>
        ${!freeMode && !plans.length ? '<p class="login-error" role="alert">No hay planes activos disponibles. Configura un plan antes de agregar clientes.</p>' : ""}
        <p class="form-help">Comparte la contraseña inicial de forma privada. Se guarda protegida y no se muestra en el panel.</p>
        ${freeMode ? "" : '<p class="form-help">El plan queda pendiente hasta que Administración registre el pago recibido.</p>'}
        <p class="login-error" id="client-form-error" role="alert"></p>
        <button class="save-map-button" type="submit" ${freeMode || plans.length ? "" : "disabled"}>Crear cuenta de cliente <span aria-hidden="true">↗</span></button>
      </form>
  ` : "";
  return `
    <div class="admin-section-heading"><div><p class="eyebrow">RELACIÓN CON COMERCIANTES</p><h3>Clientes</h3><p>Crea y consulta las cuentas de los dueños de locales.</p></div><div class="admin-section-actions"><span class="admin-section-count">${clients.length} clientes</span><button type="button" class="admin-create-button" data-toggle-admin-create="clients">${adminCreateMode.clients ? "Cancelar" : "+ Nuevo cliente"}</button></div></div>
    ${clientForm ? `<div class="admin-module-grid">${clientForm}<div class="admin-client-list"><h4>Directorio de clientes</h4><div class="admin-record-list">${content}</div></div></div>` : `<div class="admin-client-list"><h4 class="admin-list-heading">Listado de clientes</h4><div class="admin-record-list">${content}</div></div>`}
  `;
}

function renderPaymentsSection(payments) {
  const content = payments.length
    ? payments.map((payment) => `
        <article class="admin-record payment-record">
          <div class="admin-record-main"><span class="admin-record-avatar payment-avatar">$</span><div><strong>${escapeHtml(payment.client_name || payment.client_email)}</strong><small>${escapeHtml(payment.business_name || "Sin local asociado")} · ${escapeHtml(payment.plan_name || "Plan no especificado")}</small></div></div>
          <div class="admin-payment-amount">${new Intl.NumberFormat("es-CL", { style: "currency", currency: payment.currency || "CLP", maximumFractionDigits: 0 }).format(payment.amount_clp)}</div>
          <div class="admin-record-meta"><span class="status-pill status-${escapeHtml(payment.status)}">${escapeHtml(payment.status)}</span><small>${payment.payment_method === "cash" ? "Efectivo" : "Virtual"} · ${escapeHtml(formatAdminDate(payment.paid_at || payment.created_at))}</small></div>
        </article>
      `).join("")
    : '<div class="admin-empty-state"><span>$</span><strong>No hay pagos registrados</strong><small>Los registros de pago de tus clientes aparecerán aquí para consulta.</small></div>';
  return `
    <div class="admin-section-heading"><div><p class="eyebrow">SEGUIMIENTO DE CUENTAS</p><h3>Pagos</h3><p>Historial de pagos recibidos y registrados por Administración.</p></div><span class="admin-section-count">${payments.length} registros</span></div>
    <div class="admin-record-list">${content}</div>
  `;
}

function renderClientAccountSection(account) {
  const currency = new Intl.NumberFormat("es-CL", { style: "currency", currency: "CLP", maximumFractionDigits: 0 });
  const freeMode = account.site_mode === "free";
  const planLabel = freeMode
    ? "Gratuito · 1 publicación"
    : account.plan
    ? `${account.plan.name} · ${currency.format(account.plan.amount_clp + account.plan.featured_slots * account.plan.quoted_featured_unit_price_clp)} / mes${account.plan.featured_slots ? ` (${account.plan.featured_slots} destacado${account.plan.featured_slots === 1 ? "" : "s"})` : ""}`
    : "Sin plan asignado";
  const renewalAvailabilityMessage = account.membership?.expires_on
    ? `Disponible desde un día antes del vencimiento (${formatAdminDate(account.membership.expires_on)}); también después de vencer.`
    : account.plan
      ? "La renovación o el cambio de plan se habilita un día antes del vencimiento de un plan pagado."
      : "Selecciona un plan para habilitar tu publicación cuando Administración confirme el pago.";
  const activePublications = account.publications.filter(
    (publication) => publication.status === "active"
  );
  const remainingSlots = Math.max(0, account.business_limit - account.business_count);
  const availableSlots = account.is_paid ? remainingSlots : 0;
  const highlightedPublications = account.publications.filter((publication) => (
    publication.status === "active"
    && (publication.paid_featured_status === "active"
      || (publication.featuredByOwner && account.plan?.featured_slots > 0))
  ));
  const pendingPromotions = account.publications.filter(
    (publication) => publication.paid_featured_status === "pending"
  );
  const planFeaturedSlots = account.plan?.featured_slots || 0;
  const selectedPlanFeatureCount = activePublications.filter(
    (publication) => publication.featuredByOwner
  ).length;
  const planFeaturedBusinessOptions = activePublications.map((publication) => {
    const alreadySelected = publication.featuredByOwner;
    return `
      <label class="featured-publication-option">
        <input type="checkbox" name="business_ids" value="${escapeHtml(publication.id)}"
          ${alreadySelected ? "checked" : ""}
          ${selectedPlanFeatureCount >= planFeaturedSlots && !alreadySelected ? "disabled" : ""} />
        <span>${escapeHtml(publication.name)}<small>${alreadySelected ? "Incluida en tu plan" : "Usa un cupo incluido en tu plan"}</small></span>
      </label>
    `;
  }).join("");
  const featuredBusinessOptions = activePublications.map((publication) => {
    const promotionStatus = publication.paid_featured_status;
    const hasPlanFeature = publication.featuredByOwner && account.plan?.featured_slots > 0;
    const unavailable = promotionStatus === "pending"
      || promotionStatus === "active"
      || hasPlanFeature;
    const statusText = promotionStatus === "pending"
      ? "Pago pendiente de confirmación"
      : promotionStatus === "active"
        ? `Promocionada hasta ${formatAdminDate(publication.paid_featured_expires_at)}`
        : hasPlanFeature
          ? "Incluida en un cupo anterior del plan"
          : `${currency.format(account.featured_price_per_publication)} / mes`;
    return `
      <label class="featured-publication-option">
        <input type="checkbox" name="business_ids" value="${escapeHtml(publication.id)}"
          ${promotionStatus === "active" || hasPlanFeature ? "checked" : ""}
          ${unavailable ? "disabled" : ""} />
        <span>${escapeHtml(publication.name)}<small>${escapeHtml(statusText)}</small></span>
      </label>
    `;
  }).join("");
  const stories = account.stories || [];
  const storyList = stories.length
    ? stories.map((story) => {
      const businessName = account.publications.find((publication) => publication.id === story.business_id)?.name || "Local";
      const storyContent = story.image_url
        ? `<img class="client-story-thumbnail" src="${escapeHtml(safeUrl(story.image_thumbnail_url || story.image_url))}" alt="" />`
        : `<span class="client-story-text">${escapeHtml(story.text)}</span>`;
      return `
        <article class="client-story-item">
          ${storyContent}
          <div class="client-story-copy">
            <strong>${escapeHtml(businessName)}</strong>
            <small>Vence ${escapeHtml(new Intl.DateTimeFormat("es-CL", { hour: "2-digit", minute: "2-digit" }).format(new Date(story.expires_at)))}</small>
          </div>
          <button type="button" class="record-action delete-action" data-delete-story="${escapeHtml(story.id)}">Eliminar</button>
        </article>
      `;
    }).join("")
    : '<p class="form-help">Aún no tienes historias activas. Abre tu local en el catálogo y pulsa su foto de perfil para agregar una.</p>';
  const superfeaturedStatusLabels = {
    pending_payment: "Pago pendiente de confirmación",
    pending_design: "Pago confirmado · preparar contenido",
    pending_review: "Contenido pendiente de aprobación",
    active: "Publicado",
    rejected: "No aprobado",
    expired: "Vencido",
    cancelled: "Cancelado"
  };
  const superfeaturedBannerList = (account.superfeatured_banners || []).length
    ? account.superfeatured_banners.map((banner) => `
        <article class="admin-record">
          <div class="admin-record-main">
            <span class="admin-record-avatar">✦</span>
            <div><strong>${escapeHtml(banner.title)}</strong><small>${banner.duration_days} ${banner.duration_days === 1 ? "día" : "días"} · ${currency.format(banner.amount_clp)}</small></div>
          </div>
          <div class="admin-record-meta">
            <span class="status-pill status-${escapeHtml(banner.status)}">${escapeHtml(banner.status === "pending_design" && banner.content_mode === "admin" ? "Pago confirmado · en diseño por Administración" : banner.status === "pending_design" ? "Pago confirmado · sube tu diseño" : superfeaturedStatusLabels[banner.status] || banner.status)}</span>
            ${banner.status === "active" && banner.expires_at ? `<small>Vence ${escapeHtml(formatAdminDate(banner.expires_at))}</small>` : ""}
            ${banner.brief ? `<small>${escapeHtml(banner.brief)}</small>` : ""}
            ${banner.status === "pending_design" && banner.content_mode === "customer"
              ? `<form class="client-superfeatured-upload-form" data-banner-id="${escapeHtml(banner.id)}"><label>Sube tu banner cuadrado<input name="banner_image" type="file" accept="image/jpeg,image/png,image/webp,image/gif" required /></label><p class="login-error" role="alert"></p><button class="record-action" type="submit">Enviar a revisión</button></form>`
              : banner.status === "pending_design"
                ? "<small>Administración está preparando tu diseño.</small>"
                : ""}
          </div>
        </article>
      `).join("")
    : '<div class="admin-empty-state"><strong>Aún no tienes banners superdestacados.</strong></div>';
  const editingPublication = account.publications.find(
    (publication) => publication.id === clientPublicationEditId
  );
  const publicationList = account.publications.length
    ? account.publications.map((publication) => `
        <article class="admin-record">
          <div class="admin-record-main"><span class="admin-record-avatar">${escapeHtml(publication.name.slice(0, 1).toUpperCase())}</span><div><strong>${escapeHtml(publication.name)}</strong><small>${escapeHtml(publication.category)}</small></div></div>
          <div class="admin-record-meta">
            <span class="status-pill status-${escapeHtml(publication.status)}">${escapeHtml(publication.status === "active" ? "Publicada" : publication.status === "pending_review" ? "En revisión" : publication.status === "suspended" ? "Suspendida por vencimiento o pausa" : publication.status === "archived" ? "Archivada" : "Borrador")}</span>
            <small>${publication.paid_featured_status === "active"
              ? `Destacada hasta ${escapeHtml(formatAdminDate(publication.paid_featured_expires_at))}`
              : publication.paid_featured_status === "pending"
                ? "Destacado pendiente de confirmación"
                : publication.featuredByOwner && account.plan?.featured_slots > 0
                  ? "Destacada por tu plan"
                  : "No destacada"}</small>
          </div>
          <div class="admin-record-actions"><button type="button" class="record-action" data-edit-client-publication="${escapeHtml(publication.id)}">Editar ficha</button><button type="button" class="record-action delete-action" data-delete-client-publication="${escapeHtml(publication.id)}">Eliminar</button></div>
        </article>
      `).join("")
    : '<div class="admin-empty-state"><strong>Aún no has enviado publicaciones</strong></div>';
  const publicationForm = editingPublication
    ? `
      <form class="admin-form-card admin-publication-form client-publication-form" id="client-publication-edit-form" data-publication-id="${escapeHtml(editingPublication.id)}">
        <h3>Editar ${escapeHtml(editingPublication.name)}</h3>
        <p class="form-help">Los cambios de una ficha publicada se revisarán antes de volver a mostrarse.</p>
        ${renderPublicationEditorFields(editingPublication)}
        <p class="login-error publication-form-error" role="alert"></p>
        <div class="publication-form-actions">
          <button class="save-map-button publication-submit" type="submit">Guardar cambios</button>
          <button class="record-action" type="button" data-cancel-client-publication-edit>Cancelar y limpiar</button>
        </div>
      </form>
    `
    : clientPublicationFormOpen && account.can_publish
      ? `
        <form class="admin-form-card admin-publication-form client-publication-form" id="client-publication-form">
          <h3>Nueva publicación · ${availableSlots} ${availableSlots === 1 ? "cupo disponible" : "cupos disponibles"}</h3>
          ${renderPublicationEditorFields()}
          <p class="login-error publication-form-error" role="alert"></p>
          <button class="save-map-button publication-submit" type="submit">Enviar ficha a revisión</button>
        </form>
      `
      : !account.is_paid
      ? `
        <div class="client-payment-notice">
          <strong>Plan pendiente o vencido</strong>
          <p>${account.membership?.expires_on ? `Tu plan venció el ${escapeHtml(formatAdminDate(account.membership.expires_on))}.` : "Tu plan aún no registra un pago aprobado."} La administración debe registrar el pago para habilitar tus publicaciones.</p>
        </div>
      `
      : account.can_publish
      ? ""
      : `
        <div class="client-payment-notice">
          <strong>Alcanzaste el cupo de tu plan</strong>
          <p>Tu plan permite ${account.business_limit} publicaciones. Contacta a Administración para liberar un cupo o solicitar un plan con más cupos.</p>
        </div>
      `;
  return `
    <div class="client-dashboard">
      <header class="client-dashboard-header">
        <div><p class="eyebrow">CUENTA COMERCIAL</p><h2 id="dialog-title">Mi cuenta</h2><p>${freeMode ? "Administra tu publicación gratuita." : "Administra tus datos, plan y publicaciones."}</p></div>
        <button class="admin-signout" type="button" data-action="logout">Cerrar sesión</button>
      </header>
      <form class="admin-form-card client-profile-form" id="client-profile-form">
        <h3>Mis datos personales</h3>
        <label>Nombre completo<input name="full_name" type="text" maxlength="120" value="${escapeHtml(account.client.full_name)}" required /></label>
        <label>Correo electrónico<input name="email" type="email" maxlength="254" value="${escapeHtml(account.client.email)}" required /></label>
        <label>Teléfono<input name="phone" type="tel" maxlength="40" value="${escapeHtml(account.client.phone)}" /></label>
        <label>Dirección<input name="address" type="text" maxlength="255" autocomplete="street-address" value="${escapeHtml(account.client.address || "")}" placeholder="Calle, número y comuna" /></label>
        <p class="login-error" role="alert"></p>
        <button class="save-map-button" type="submit">Guardar datos personales</button>
      </form>
      <section class="client-account-overview" aria-label="Resumen de plan y publicaciones">
        <article class="client-overview-card">
          <div class="client-overview-heading"><span>${freeMode ? "MODO DEL SITIO" : "PLAN CONTRATADO"}</span><span class="status-pill ${account.is_paid ? "status-active" : "status-draft"}">${freeMode ? "Gratuito" : account.is_paid ? "Vigente" : account.membership?.expires_on ? "Vencido" : "Pago pendiente"}</span></div>
          <strong>${escapeHtml(planLabel)}</strong>
          <dl class="client-plan-dates">
            ${freeMode
              ? "<div><dt>Publicaciones por cuenta</dt><dd>1</dd></div>"
              : `<div><dt>Inicio del período</dt><dd>${account.membership?.paid_at ? escapeHtml(formatAdminDate(account.membership.paid_at)) : "Pendiente de pago"}</dd></div>
                <div><dt>Vencimiento</dt><dd>${account.membership?.expires_on ? escapeHtml(formatAdminDate(account.membership.expires_on)) : "Sin fecha registrada"}</dd></div>
                <div><dt>Publicaciones contratadas</dt><dd>${account.business_limit}</dd></div>`}
          </dl>
          ${freeMode
            ? '<p class="form-help">Una publicación por cuenta, sin cobros asociados.</p>'
            : account.pending_plan_request ? `<p class="form-help">Solicitud de cambio pendiente: ${escapeHtml(account.pending_plan_request.plan_name)} · ${currency.format(account.pending_plan_request.total_amount_clp)}.</p>` : ""}
          ${!freeMode && !account.is_paid ? `<p class="form-help">${account.membership?.expires_on ? "El plan venció. La administración debe registrar el pago de renovación." : "La administración debe registrar el pago para habilitar las publicaciones."}</p>` : ""}
        </article>
        ${freeMode ? "" : `<article class="client-overview-card">
          <div class="client-overview-heading"><span>DESTACADOS</span><strong>${highlightedPublications.length} activas</strong></div>
          <p>${pendingPromotions.length
            ? `${pendingPromotions.length} ${pendingPromotions.length === 1 ? "solicitud" : "solicitudes"} pendiente${pendingPromotions.length === 1 ? "" : "s"} de confirmación.`
            : highlightedPublications.length
              ? "Tus publicaciones destacadas y sus fechas aparecen en el listado."
              : "No tienes publicaciones destacadas. Puedes solicitarlas por un pago mensual adicional."}</p>
        </article>`}
        <article class="client-overview-card client-quota-card">
          <div class="client-overview-heading"><span>CUPOS DE PUBLICACIÓN</span><strong>${availableSlots} disponibles</strong></div>
          <p>${account.business_count} de ${account.business_limit} cupos utilizados${freeMode ? " en el modo gratuito." : " según tu plan."}</p>
        </article>
      </section>
      ${freeMode ? "" : account.can_request_plan_renewal ? `
        <form class="admin-form-card client-plan-renewal-form" id="client-plan-renewal-form">
          <h3>${account.plan ? "Renovar o cambiar plan" : "Contratar plan mensual"}</h3>
          <p class="form-help">${account.plan ? "Puedes solicitarlo desde un día antes del vencimiento y también después. Tu cuenta y publicaciones se conservan; la nueva vigencia se suma al tiempo restante." : "Elige el plan que habilitará tu publicación. Administración confirmará el pago."}</p>
          ${renderPlanFeaturedChoices(account.available_plans || [], {
            selectedPlanId: account.plan?.id || "",
            featuredSlots: account.plan?.featured_slots || 0,
            featuredUnitPrice: account.featured_price_per_publication
          })}
          <p class="login-error" role="alert"></p>
          <button class="save-map-button" type="submit">${account.plan ? "Solicitar renovación o cambio" : "Solicitar plan"}</button>
        </form>
      ` : !freeMode ? `
        <div class="client-payment-notice client-renewal-locked">
          <strong>Renovar o cambiar plan</strong>
          <p>${escapeHtml(renewalAvailabilityMessage)}</p>
        </div>
      ` : ""}
      ${!freeMode && account.is_paid && planFeaturedSlots > 0 && activePublications.length ? `
        <form class="admin-form-card client-plan-featured-publications-form" id="client-plan-featured-publications-form"
          data-max-slots="${planFeaturedSlots}">
          <h3>Destacados incluidos en tu plan</h3>
          <p class="form-help">Tu plan incluye hasta ${planFeaturedSlots} publicaciones destacadas sin un cobro adicional. Elige cuáles ocuparán esos cupos.</p>
          <div class="featured-publication-options">${planFeaturedBusinessOptions}</div>
          <p class="form-help" data-plan-featured-count>${selectedPlanFeatureCount} de ${planFeaturedSlots} cupos seleccionados.</p>
          <p class="login-error" role="alert"></p>
          <button class="save-map-button" type="submit">Guardar destacados del plan</button>
        </form>
      ` : ""}
      ${!freeMode && account.is_paid && activePublications.length ? `
        <form class="admin-form-card client-featured-publications-form" id="client-featured-publications-form"
          data-unit-price="${account.featured_price_per_publication}">
          <h3>Promocionar publicaciones en Destacados</h3>
          <p class="form-help">Servicio opcional: ${currency.format(account.featured_price_per_publication)} al mes por publicación. Se activará después de que Administración confirme el pago.</p>
          <div class="featured-publication-options">${featuredBusinessOptions}</div>
          <p class="form-help" data-featured-promotion-quote>Selecciona una o más publicaciones para ver el total mensual.</p>
          <p class="login-error" role="alert"></p>
          <button class="save-map-button" type="submit"
            ${activePublications.some((publication) => !publication.paid_featured_status && !(publication.featuredByOwner && account.plan?.featured_slots > 0)) ? "" : "disabled"}>
            PROMOCIONAR SELECCIÓN
          </button>
        </form>
      ` : ""}
      ${freeMode ? "" : `<section class="client-superfeatured-banners">
        <div class="client-publications-heading">
          <div><h3>Banner superdestacado</h3><span>${currency.format(account.superfeatured_banner_daily_price || 0)} por día</span></div>
        </div>
        <p class="form-help">Compra espacio en Parral en movimiento por los días que necesites. Después de confirmar el pago, puedes subir tu diseño o solicitar que Administración lo prepare. Todo banner se aprueba antes de publicarse y la vigencia comienza ese día.</p>
        <form class="admin-form-card client-superfeatured-banner-form" id="client-superfeatured-banner-form"
          data-daily-rate="${account.superfeatured_banner_daily_price || 0}">
          <label>¿Qué quieres promocionar?<input name="title" type="text" maxlength="120" required /></label>
          <label>¿Quién prepara el banner?
            <select name="content_mode">
              <option value="admin" selected>Administración diseña el banner</option>
              <option value="customer">Yo subiré el diseño</option>
            </select>
          </label>
          <label>Información para el diseño (requerida si diseña Administración)<textarea name="brief" maxlength="1000" rows="3" placeholder="Texto, contacto, producto o mensaje principal"></textarea></label>
          <label>Enlace al hacer clic (opcional)<input name="target_url" type="url" maxlength="2048" placeholder="https://ejemplo.cl" /></label>
          <label>Días de publicación<input name="duration_days" type="number" min="1" max="3650" step="1" required /></label>
          <p class="form-help" data-superfeatured-banner-quote>Elige la cantidad de días para calcular el total.</p>
          <p class="login-error" role="alert"></p>
          <button class="save-map-button" type="submit" ${account.superfeatured_banner_daily_price > 0 ? "" : "disabled"}>Solicitar banner superdestacado</button>
        </form>
        <div class="admin-record-list">${superfeaturedBannerList}</div>
      </section>`}
      <section class="client-publications">
        <div class="client-publications-heading">
          <div><h3>Mis publicaciones</h3><span>${account.business_count} de ${account.business_limit} utilizadas</span></div>
          <button type="button" class="save-map-button client-new-publication-button"
            data-toggle-client-publication ${account.can_publish ? "" : "disabled"}>
            ${clientPublicationFormOpen ? "Cancelar" : "Nueva publicación"}
            <small>${availableSlots} ${availableSlots === 1 ? "cupo disponible" : "cupos disponibles"}</small>
          </button>
        </div>
        <div class="admin-record-list">${publicationList}</div>
        ${publicationForm}
      </section>
      <section class="client-stories">
        <div class="client-stories-heading">
          <div><h3>Historias</h3><p>Publica hasta 5 historias por local cada 24 horas desde su foto de perfil.</p></div>
          <span>${stories.length} activas</span>
        </div>
        <div class="client-story-list">${storyList}</div>
      </section>
    </div>
  `;
}

function updateFeaturedPromotionQuote(form) {
  const quote = form.querySelector("[data-featured-promotion-quote]");
  if (!quote) return;
  const unitPrice = Number(form.dataset.unitPrice);
  const selectedCount = form.querySelectorAll('input[name="business_ids"]:checked:not(:disabled)').length;
  const currency = new Intl.NumberFormat("es-CL", {
    style: "currency",
    currency: "CLP",
    maximumFractionDigits: 0
  });
  quote.textContent = selectedCount
    ? `Total mensual: ${currency.format(selectedCount * unitPrice)} por ${selectedCount} publicación${selectedCount === 1 ? "" : "es"}.`
    : "Selecciona una o más publicaciones para ver el total mensual.";
}

function updateSuperfeaturedBannerQuote(form) {
  const quote = form.querySelector("[data-superfeatured-banner-quote]");
  if (!quote) return;
  const daysInput = form.elements.namedItem("duration_days")
    || form.elements.namedItem("superfeatured_banner_days");
  const days = Number(daysInput?.value || 0);
  const dailyRate = Number(form.dataset.dailyRate || quote.dataset.dailyRate || 0);
  const currency = new Intl.NumberFormat("es-CL", {
    style: "currency",
    currency: "CLP",
    maximumFractionDigits: 0
  });
  if (dailyRate <= 0) {
    quote.textContent = "El banner superdestacado no está disponible actualmente.";
  } else if (Number.isInteger(days) && days > 0) {
    quote.textContent = `Total: ${days} ${days === 1 ? "día" : "días"} × ${currency.format(dailyRate)} = ${currency.format(days * dailyRate)}.`;
  } else {
    quote.textContent = "Selecciona los días para calcular el total.";
  }
}

function updatePlanFeaturedCount(form) {
  const maximum = Number(form.dataset.maxSlots);
  const selected = form.querySelectorAll('input[name="business_ids"]:checked').length;
  const count = form.querySelector("[data-plan-featured-count]");
  if (count) count.textContent = `${selected} de ${maximum} cupos seleccionados.`;
  form.querySelectorAll('input[name="business_ids"]').forEach((input) => {
    input.disabled = selected >= maximum && !input.checked;
  });
}

function clearPublicationPhotos() {
  publicationPhotos.forEach((photo) => {
    if (photo.previewUrl.startsWith("blob:")) URL.revokeObjectURL(photo.previewUrl);
  });
  publicationPhotos = [];
  if (publicationCoverPreviewUrl.startsWith("blob:")) URL.revokeObjectURL(publicationCoverPreviewUrl);
  publicationCoverPreviewUrl = "";
  if (publicationLogoPreviewUrl.startsWith("blob:")) URL.revokeObjectURL(publicationLogoPreviewUrl);
  publicationLogoPreviewUrl = "";
  publicationProfileCrop = { zoom: 1, horizontal: 50, vertical: 50 };
}

function setPublicationPhotos(photos = []) {
  clearPublicationPhotos();
  publicationPhotos = photos.map((imageUrl) => ({
    file: null,
    imageUrl,
    previewUrl: safeUrl(imageUrl)
  }));
  renderPublicationPhotoPreview();
}

function renderPublicationPhotoPreview() {
  const preview = document.querySelector("#publication-image-preview");
  const count = document.querySelector("#publication-image-count");
  if (!preview || !count) return;
  count.textContent = `${publicationPhotos.length} / 10 fotos`;
  preview.innerHTML = publicationPhotos.map((photo, index) => `
    <div class="publication-image-item">
      <img src="${escapeHtml(photo.previewUrl)}" alt="Vista previa de foto ${index + 1}" />
      <button type="button" data-remove-publication-photo="${index}" aria-label="Quitar foto ${index + 1}">×</button>
    </div>
  `).join("");
}

function renderPublicationCoverPreview(source) {
  const preview = document.querySelector("#publication-cover-preview");
  if (!preview) return;
  preview.innerHTML = source
    ? `<div class="publication-cover-preview-image"><img src="${escapeHtml(source)}" alt="Vista previa de la imagen de portada" /><button type="button" data-remove-publication-cover aria-label="Quitar imagen de portada">×</button></div>`
    : "<span>La vista previa de la portada aparecerá aquí.</span>";
}

async function validatePublicationCoverFile(file) {
  const supportedTypes = ["image/gif", "image/jpeg", "image/png", "image/webp"];
  if (!supportedTypes.includes(file.type)) {
    throw new Error("La portada debe estar en formato GIF, JPG, PNG o WebP.");
  }
  if (file.size > 10 * 1024 * 1024) {
    throw new Error("La imagen de portada debe pesar hasta 10 MB.");
  }

  const previewUrl = URL.createObjectURL(file);
  await new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = resolve;
    image.onerror = () => reject(new Error("No se pudo leer la imagen de portada."));
    image.src = previewUrl;
  }).catch((error) => {
    URL.revokeObjectURL(previewUrl);
    throw error;
  });
  return { previewUrl };
}

async function uploadPublicationPhotos(uploadImage) {
  for (const photo of publicationPhotos) {
    if (photo.file && !photo.imageUrl) photo.imageUrl = await uploadImage(photo.file);
  }
  return publicationPhotos.map((photo) => photo.imageUrl).filter(Boolean);
}

function readPublicationPayload(formData, photos, logoUrl, coverImageUrl) {
  const latitude = formData.get("latitude");
  const longitude = formData.get("longitude");
  return {
    owner_id: formData.get("owner_id"),
    category_id: formData.get("category_id"),
    name: formData.get("name"),
    description: formData.get("description"),
    address: formData.get("address"),
    phone: formData.get("phone"),
    email: formData.get("email"),
    whatsapp_phone: formData.get("whatsapp_phone"),
    logo_url: logoUrl,
    cover_image_url: coverImageUrl,
    latitude: latitude ? Number(latitude) : null,
    longitude: longitude ? Number(longitude) : null,
    photos,
    social_links: {
      instagram: formData.get("instagram"),
      facebook: formData.get("facebook"),
      website: formData.get("website")
    }
  };
}

async function refreshPublisherAccount() {
  clientAccount = await loadPublisherAccount();
  renderAccountDialog("client-account", clientAccount);
  const editingPublication = clientAccount.publications.find(
    (publication) => publication.id === clientPublicationEditId
  );
  setPublicationPhotos(editingPublication?.photos || []);
  if (document.querySelector("#publication-map-picker")) {
    await initializePublicationLocationPicker();
  }
}

async function cropPublicationProfileImage(file) {
  const sourceUrl = URL.createObjectURL(file);
  try {
    const image = new Image();
    await new Promise((resolve, reject) => {
      image.onload = resolve;
      image.onerror = () => reject(new Error("No se pudo leer la foto de perfil seleccionada."));
      image.src = sourceUrl;
    });
    if (!image.naturalWidth || !image.naturalHeight) {
      throw new Error("La foto de perfil no tiene dimensiones válidas.");
    }
    const zoom = Math.max(1, Math.min(3, publicationProfileCrop.zoom));
    const cropSize = Math.min(image.naturalWidth, image.naturalHeight) / zoom;
    const sourceX = (image.naturalWidth - cropSize) * (publicationProfileCrop.horizontal / 100);
    const sourceY = (image.naturalHeight - cropSize) * (publicationProfileCrop.vertical / 100);
    const canvas = document.createElement("canvas");
    canvas.width = 600;
    canvas.height = 600;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("No se pudo preparar la foto de perfil.");
    context.drawImage(image, sourceX, sourceY, cropSize, cropSize, 0, 0, 600, 600);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.92));
    if (!blob) throw new Error("No se pudo recortar la foto de perfil.");
    const fileName = file.name.replace(/\.[^.]+$/, "") || "foto-perfil";
    return new File([blob], `${fileName}-perfil.jpg`, { type: "image/jpeg" });
  } finally {
    URL.revokeObjectURL(sourceUrl);
  }
}

async function submitPublicationForm(form, type) {
  const submitButton = form.querySelector('button[type="submit"]');
  const errorElement = form.querySelector(".publication-form-error");
  if (!form.checkValidity()) {
    const invalidField = form.querySelector(":invalid");
    const validationMessages = {
      owner_id: "Selecciona el cliente propietario de la publicación.",
      category_id: "Selecciona una categoría.",
      name: "Ingresa el nombre del local."
    };
    errorElement.textContent = validationMessages[invalidField?.name]
      || invalidField?.validationMessage
      || "Revisa los campos obligatorios antes de guardar.";
    invalidField?.focus();
    return;
  }
  const formData = new FormData(form);
  submitButton.disabled = true;
  errorElement.textContent = "";
  try {
    const uploadImage = type.startsWith("client")
      ? uploadPublisherBusinessImage
      : uploadBusinessImage;
    const uploadCoverImage = type.startsWith("client")
      ? uploadPublisherBusinessCoverImage
      : uploadBusinessCoverImage;
    const photos = await uploadPublicationPhotos(uploadImage);
    const selectedProfileImage = formData.get("profile_image");
    const profileImageFile = selectedProfileImage && selectedProfileImage.size > 0
      ? await cropPublicationProfileImage(selectedProfileImage)
      : null;
    const logoUrl = profileImageFile
      ? await uploadImage(profileImageFile)
      : formData.get("logo_url");
    const coverFile = formData.get("cover_image");
    const coverImageUrl = coverFile && coverFile.size > 0
      ? await uploadCoverImage(coverFile)
      : formData.get("cover_image_url");
    const payload = readPublicationPayload(formData, photos, logoUrl, coverImageUrl);
    if (type === "admin-create") {
      await createAdminPublication(payload);
      adminSummary.businesses += 1;
      const stats = dialogContent.querySelector(".admin-overview > div:nth-child(2) strong");
      if (stats) stats.textContent = adminSummary.businesses;
      await renderAdminSection("publications");
      showToast("Ficha guardada como borrador en Publicaciones.");
    } else if (type === "admin-edit") {
      await updateAdminPublication(form.dataset.adminPublicationEdit, payload);
      adminPublicationEditId = "";
      await refreshPortalDirectory();
      await renderAdminSection("publications");
      showToast("Publicación actualizada.");
    } else if (type === "client-create") {
      await createPublisherPublication(payload);
      clientPublicationFormOpen = false;
      await refreshPublisherAccount();
      showToast("Ficha enviada a revisión.");
    } else {
      await updatePublisherPublication(form.dataset.publicationId, payload);
      await refreshPublisherAccount();
      await refreshPortalDirectory();
      showToast("Cambios guardados para revisión.");
    }
  } catch (error) {
    errorElement.textContent = error.message;
  } finally {
    if (submitButton.isConnected) submitButton.disabled = false;
  }
}

function renderAdminSuperfeaturedBannerManagement(banners, maxFileSize) {
  const currency = new Intl.NumberFormat("es-CL", {
    style: "currency",
    currency: "CLP",
    maximumFractionDigits: 0
  });
  const statusLabels = {
    pending_payment: "Pago pendiente",
    pending_design: "Pago confirmado · diseño pendiente",
    pending_review: "Pendiente de aprobación",
    active: "Publicado",
    rejected: "No aprobado",
    expired: "Vencido",
    cancelled: "Cancelado"
  };
  const bannerRows = banners.map((banner) => {
    const preview = banner.image_url
      ? `<img class="admin-motion-media-thumbnail" src="${escapeHtml(safeUrl(banner.thumbnail_url || banner.image_url))}" alt="" loading="lazy" />`
      : '<span class="admin-record-avatar">✦</span>';
    let action = "";
    if (banner.status === "pending_payment") {
      action = `<button type="button" class="record-action" data-confirm-superfeatured-banner="${escapeHtml(banner.id)}">Confirmar pago recibido</button>`;
    } else if (
      banner.status === "pending_design"
      && (banner.is_admin_created || banner.content_mode === "admin")
    ) {
      action = `
        <form class="admin-superfeatured-upload-form" data-banner-id="${escapeHtml(banner.id)}">
          <label>Diseño cuadrado JPG, PNG, WebP o GIF
            <input name="banner_image" type="file" accept="image/jpeg,image/png,image/webp,image/gif" required />
          </label>
          <p class="login-error" role="alert"></p>
          <button class="record-action" type="submit">Enviar diseño a revisión</button>
        </form>
      `;
    } else if (banner.status === "pending_design") {
      action = "<small>Esperando que el cliente suba el diseño.</small>";
    } else if (banner.status === "pending_review") {
      action = `<button type="button" class="record-action" data-approve-superfeatured-banner="${escapeHtml(banner.id)}">Aprobar y publicar</button>`;
    }
    const owner = banner.is_admin_created
      ? "Creado por Administración · sin cobro"
      : `${escapeHtml(banner.client_name)} · ${escapeHtml(banner.client_email)}`;
    const amount = banner.is_admin_created ? "Administrativo" : currency.format(banner.amount_clp);
    return `
      <article class="admin-record admin-superfeatured-record">
        <div class="admin-record-main">${preview}<div>
          <strong>${escapeHtml(banner.title)}</strong>
          <small>${owner} · ${banner.duration_days} ${banner.duration_days === 1 ? "día" : "días"} · ${amount}</small>
          ${banner.brief ? `<small>${escapeHtml(banner.brief)}</small>` : ""}
        </div></div>
        <div class="admin-record-meta">
          <span class="status-pill status-${escapeHtml(banner.status)}">${escapeHtml(statusLabels[banner.status] || banner.status)}</span>
          ${banner.expires_at ? `<small>${banner.status === "active" ? "Vence" : "Vigencia"} ${escapeHtml(formatAdminDate(banner.expires_at))}</small>` : ""}
          ${action}
        </div>
      </article>
    `;
  }).join("");

  return `
    <section class="admin-dynamic-priority">
      <div class="admin-section-heading">
        <div><p class="eyebrow">CONTENIDO DINÁMICO PRIORITARIO</p><h3>Banners prioritarios</h3><p>Estos elementos aparecen primero, arriba del resto del contenido dinámico de la portada.</p></div>
        <span class="admin-section-count">${banners.length} campañas</span>
      </div>
      <form class="admin-form-card admin-superfeatured-create-form" id="admin-superfeatured-banner-create-form">
        <h4>Publicar contenido de Administración</h4>
        <p class="form-help">Este espacio es gratuito y queda visible solo después de cargar y aprobar el diseño.</p>
        <label>Título<input name="title" type="text" maxlength="120" required /></label>
        <label>Información del banner<textarea name="brief" maxlength="1000" rows="2" placeholder="Mensaje principal (opcional)"></textarea></label>
        <label>Enlace al hacer clic (opcional)<input name="target_url" type="url" maxlength="2048" placeholder="https://ejemplo.cl" /></label>
        <label>Días de publicación<input name="duration_days" type="number" min="1" max="3650" step="1" required /></label>
        <p class="login-error" role="alert"></p>
        <button class="save-map-button" type="submit">Agregar contenido prioritario</button>
      </form>
      <div class="admin-record-list">${bannerRows || '<div class="admin-empty-state"><strong>No hay contenido dinámico prioritario.</strong></div>'}</div>
      <p class="admin-form-hint">Diseño cuadrado · archivos de hasta ${Math.floor(maxFileSize / (1024 * 1024))} MB.</p>
    </section>
  `;
}

async function renderAdminSection(section) {
  if (section === "superfeatured-banners") section = "motion-media";
  const sectionContainer = document.querySelector("#admin-section-content");
  if (!sectionContainer) return;
  document.querySelectorAll("[data-admin-section]").forEach((button) => {
    const active = button.dataset.adminSection === section;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-current", active ? "page" : "false");
  });
  sectionContainer.innerHTML = '<div class="admin-loading"><span class="loading-mark">✦</span><p>Cargando información…</p></div>';

  try {
    if (section === "categories") {
      sectionContainer.innerHTML = renderCategoryAdminSection();
    } else if (section === "publications") {
      clearPublicationPhotos();
      const [publications, clientData] = await Promise.all([
        loadAdminPublications(),
        loadAdminClients()
      ]);
      const selectedOwnerId = publicationOwnerPrefill;
      publicationOwnerPrefill = "";
      sectionContainer.innerHTML = renderPublicationSection(publications, clientData.clients, selectedOwnerId);
      const selectedPublication = publications.find((publication) => publication.id === adminPublicationEditId);
      if (selectedPublication) setPublicationPhotos(selectedPublication.photos);
      await initializePublicationLocationPicker();
    } else if (section === "clients") {
      const { clients, plans } = await loadAdminClients();
      sectionContainer.innerHTML = renderClientSection(clients, plans);
    } else if (section === "payments") {
      sectionContainer.innerHTML = renderPaymentsSection(await loadAdminPayments());
    } else if (section === "featured") {
      const [{ requests }, publications] = await Promise.all([
        loadAdminFeaturedPublications(),
        loadAdminPublications()
      ]);
      const statusLabels = {
        draft: "Borrador",
        pending_review: "En revisión",
        active: "Publicada",
        suspended: "Pausada",
        archived: "Archivada"
      };
      const orderedPublications = publications
        .slice()
        .sort((left, right) => String(right.created_at || "").localeCompare(String(left.created_at || "")));
      const pendingRequestsByPublication = new Map();
      requests.forEach((request) => {
        const businessIds = String(request.business_ids || "").split(",").filter(Boolean);
        businessIds.forEach((businessId, index) => {
          if (!pendingRequestsByPublication.has(businessId)) {
            pendingRequestsByPublication.set(businessId, {
              requestId: request.id,
              showConfirm: index === 0
            });
          }
        });
      });
      sectionContainer.innerHTML = `
        <div class="admin-section-heading"><div><p class="eyebrow">SELECCIÓN DE ADMINISTRACIÓN</p><h3>Destacadas</h3><p>Selecciona publicaciones existentes para destacarlas. El estado de las promociones pagadas por clientes aparece junto a cada publicación.</p></div></div>
        <form class="admin-featured-picker admin-form-card" id="admin-featured-publications-form">
          <div class="admin-featured-publication-list">
            ${orderedPublications.length ? orderedPublications.map((publication) => {
              const canFeature = publication.status === "active"
                || (publication.status === "suspended" && publication.suspension_reason === "plan_expired")
                || publication.featured_by_admin;
              const paidStatus = publication.paid_featured_status === "active"
                ? `Pago de cliente confirmado · vence ${formatAdminDate(publication.paid_featured_expires_at)}`
                : publication.paid_featured_status === "pending"
                  ? "Pago destacado pendiente de confirmación"
                  : publication.featured_by_owner && publication.owner_is_paid
                    ? "Destacada por cupo del plan del cliente"
                    : "Sin destacado pagado";
              const pendingRequest = pendingRequestsByPublication.get(publication.id);
              return `
                <div class="admin-featured-publication-row">
                  <label class="admin-featured-publication${canFeature ? "" : " is-unavailable"}">
                    <input type="checkbox" name="publication_ids" value="${escapeHtml(publication.id)}"
                      ${publication.featured_by_admin ? "checked" : ""} ${canFeature ? "" : "disabled"}>
                    <span class="admin-featured-publication-copy">
                      <strong>${escapeHtml(publication.name)}</strong>
                      <small>${escapeHtml(publication.owner_name || publication.owner_email || "Sin propietario")} · ${escapeHtml(publication.category)} · ${escapeHtml(statusLabels[publication.status] || publication.status)} · Creada ${escapeHtml(formatAdminDate(publication.created_at))}</small>
                      <span class="admin-featured-publication-status">
                        <span class="status-pill ${publication.featured_by_admin ? "status-active" : "status-draft"}">${publication.featured_by_admin ? "Destacada por Administración" : "No destacada por Administración"}</span>
                        <small>${escapeHtml(paidStatus)}</small>
                        ${canFeature ? "" : '<small>No se puede destacar hasta que la publicación esté activa.</small>'}
                      </span>
                    </span>
                  </label>
                  ${pendingRequest?.showConfirm ? `<button type="button" class="record-action" data-confirm-featured-publications="${escapeHtml(pendingRequest.requestId)}">Confirmar pago recibido</button>` : ""}
                </div>`;
            }).join("") : '<div class="admin-empty-state"><strong>No hay publicaciones para destacar.</strong></div>'}
          </div>
          <p class="login-error admin-featured-picker-error" role="alert"></p>
          <div class="admin-featured-picker-actions">
            <button class="save-map-button" type="submit" value="highlight" ${orderedPublications.some((publication) => publication.status === "active" || (publication.status === "suspended" && publication.suspension_reason === "plan_expired")) ? "" : "disabled"}>Destacar seleccionadas</button>
            <button class="record-action" type="submit" value="remove" ${orderedPublications.some((publication) => publication.featured_by_admin) ? "" : "disabled"}>Quitar destacados seleccionados</button>
          </div>
        </form>
      `;
    } else if (section === "motion-media") {
      const [mediaData, priorityData] = await Promise.all([
        loadAdminMotionMedia(),
        loadAdminSuperfeaturedBanners()
      ]);
      const { items, maxItems, maxFileSize } = mediaData;
      const fileLimitMb = Math.floor(maxFileSize / (1024 * 1024));
      const typeLabels = { gif: "GIF", video: "Video", youtube: "YouTube" };
      sectionContainer.innerHTML = `
        <div class="admin-section-heading"><div><p class="eyebrow">PARRAL EN MOVIMIENTO</p><h3>Contenido dinámico</h3><p>Agrega GIF, videos MP4/WebM o enlaces de YouTube. Se mostrarán juntos y centrados en la portada, adaptándose a cada pantalla.</p></div></div>
        <form class="admin-form-card admin-motion-media-form" id="admin-motion-media-form">
          <label>Tipo de contenido
            <select name="source_type" required ${items.length >= maxItems ? "disabled" : ""}>
              <option value="file">GIF o video</option>
              <option value="youtube">Enlace de YouTube</option>
            </select>
          </label>
          <label data-motion-file-field>Archivo GIF, MP4 o WebM
            <input name="media_file" type="file" accept=".gif,image/gif,video/mp4,video/webm" required ${items.length >= maxItems ? "disabled" : ""} />
          </label>
          <label data-motion-link-field hidden>Enlace al hacer clic en el GIF (opcional)
            <input name="target_url" type="url" maxlength="2048" placeholder="https://ejemplo.cl" disabled />
          </label>
          <label data-motion-youtube-field hidden>Enlace seguro de YouTube
            <input name="youtube_url" type="url" maxlength="2048" placeholder="https://www.youtube.com/watch?v=…" required disabled />
          </label>
          <p class="admin-form-hint">Máximo ${maxItems} contenidos en total · archivos de hasta ${fileLimitMb} MB cada uno.</p>
          <p class="login-error" role="alert"></p>
          <button class="save-map-button" type="submit" ${items.length >= maxItems ? "disabled" : ""}>Agregar contenido</button>
        </form>
        <div class="admin-section-heading admin-motion-media-list-heading"><div><h3>Elementos publicados</h3><p>${items.length} de ${maxItems} espacios utilizados</p></div></div>
        <div class="admin-record-list">${items.length ? items.map((item) => `
          <article class="admin-record">
            <div class="admin-record-main">${item.thumbnailUrl || item.type === "gif" ? `<img class="admin-motion-media-thumbnail" src="${escapeHtml(safeUrl(item.thumbnailUrl || item.url))}" alt="" loading="lazy" />` : '<span class="admin-record-avatar">▶</span>'}<div><strong>${escapeHtml(item.title || typeLabels[item.type] || item.type)}</strong><small>${escapeHtml(typeLabels[item.type] || item.type)} · Agregado ${escapeHtml(formatAdminDate(item.createdAt))}</small></div></div>
            <button type="button" class="record-action delete-action" data-delete-motion-media="${escapeHtml(item.id)}">Eliminar</button>
          </article>`).join("") : '<div class="admin-empty-state"><strong>Aún no hay contenido. Agrega el primer GIF, video o enlace de YouTube.</strong></div>'}</div>
        ${renderAdminSuperfeaturedBannerManagement(priorityData.banners, priorityData.maxFileSize)}
      `;
    } else if (section === "site-popups") {
      const { items, maxItems, maxFileSize } = await loadAdminSitePopups();
      const fileLimitMb = Math.floor(maxFileSize / (1024 * 1024));
      sectionContainer.innerHTML = `
          <div class="admin-section-heading">
            <div><p class="eyebrow">EVENTOS DE PARRAL</p><h3>Popup de portada</h3><p>Las imágenes aparecen en una ventana grande al abrir el sitio y se alternan automáticamente; también se pueden recorrer con flechas.</p></div>
            <span class="admin-section-count">${items.length} de ${maxItems} espacios</span>
          </div>
          <p class="admin-form-hint">Este espacio se gestiona directamente con Administración. No genera cobros por web ni forma parte de un plan; las condiciones y el pago se acuerdan por transferencia.</p>
          <form class="admin-form-card admin-site-popup-form" id="admin-site-popup-form">
            <label>Nombre del evento (opcional)<input name="title" type="text" maxlength="120" placeholder="Ej.: Fiesta de la Primavera" ${items.length >= maxItems ? "disabled" : ""} /></label>
            <label>Imagen JPG, PNG, WebP o GIF
              <input name="popup_image" type="file" accept="image/jpeg,image/png,image/webp,image/gif" required ${items.length >= maxItems ? "disabled" : ""} />
            </label>
            <p class="login-error" role="alert"></p>
            <button class="save-map-button" type="submit" ${items.length >= maxItems ? "disabled" : ""}>Cargar popup</button>
            <p class="admin-form-hint">Hasta ${maxItems} imágenes · máximo ${fileLimitMb} MB cada una.</p>
          </form>
          <div class="admin-record-list admin-site-popup-list">${items.length ? items.map((item) => `
            <article class="admin-record">
              <div class="admin-record-main">
                <img class="admin-site-popup-thumbnail" src="${escapeHtml(safeUrl(item.thumbnail_url || item.image_url))}" alt="" loading="lazy" />
                <div><strong>${escapeHtml(item.title)}</strong><small>Popup de portada · Cargado ${escapeHtml(formatAdminDate(item.created_at))}</small></div>
              </div>
              <button type="button" class="record-action delete-action" data-delete-site-popup="${escapeHtml(item.id)}">Eliminar</button>
            </article>
          `).join("") : '<div class="admin-empty-state"><strong>Aún no hay popups cargados.</strong></div>'}</div>
      `;
    } else if (section === "superfeatured-banners") {
      const { banners, maxFileSize } = await loadAdminSuperfeaturedBanners();
      const currency = new Intl.NumberFormat("es-CL", {
        style: "currency",
        currency: "CLP",
        maximumFractionDigits: 0
      });
      const statusLabels = {
        pending_payment: "Pago pendiente",
        pending_design: "Pago confirmado · diseño pendiente",
        pending_review: "Pendiente de aprobación",
        active: "Publicado",
        rejected: "No aprobado",
        expired: "Vencido",
        cancelled: "Cancelado"
      };
      const bannerRows = banners.map((banner) => {
        const preview = banner.image_url
          ? `<img class="admin-motion-media-thumbnail" src="${escapeHtml(safeUrl(banner.thumbnail_url || banner.image_url))}" alt="" loading="lazy" />`
          : '<span class="admin-record-avatar">✦</span>';
        let action = "";
        if (banner.status === "pending_payment") {
          action = `<button type="button" class="record-action" data-confirm-superfeatured-banner="${escapeHtml(banner.id)}">Confirmar pago recibido</button>`;
        } else if (
          banner.status === "pending_design"
          && (banner.is_admin_created || banner.content_mode === "admin")
        ) {
          action = `
            <form class="admin-superfeatured-upload-form" data-banner-id="${escapeHtml(banner.id)}">
              <label>Diseño cuadrado JPG, PNG, WebP o GIF
                <input name="banner_image" type="file" accept="image/jpeg,image/png,image/webp,image/gif" required />
              </label>
              <p class="login-error" role="alert"></p>
              <button class="record-action" type="submit">Enviar diseño a revisión</button>
            </form>
          `;
        } else if (banner.status === "pending_design") {
          action = "<small>Esperando que el cliente suba el diseño.</small>";
        } else if (banner.status === "pending_review") {
          action = `<button type="button" class="record-action" data-approve-superfeatured-banner="${escapeHtml(banner.id)}">Aprobar y publicar</button>`;
        }
        const owner = banner.is_admin_created
          ? "Creado por Administración · sin cobro"
          : `${escapeHtml(banner.client_name)} · ${escapeHtml(banner.client_email)}`;
        const amount = banner.is_admin_created ? "Administrativo" : currency.format(banner.amount_clp);
        return `
          <article class="admin-record admin-superfeatured-record">
            <div class="admin-record-main">${preview}<div>
              <strong>${escapeHtml(banner.title)}</strong>
              <small>${owner} · ${banner.duration_days} ${banner.duration_days === 1 ? "día" : "días"} · ${amount}</small>
              ${banner.brief ? `<small>${escapeHtml(banner.brief)}</small>` : ""}
            </div></div>
            <div class="admin-record-meta">
              <span class="status-pill status-${escapeHtml(banner.status)}">${escapeHtml(statusLabels[banner.status] || banner.status)}</span>
              ${banner.expires_at ? `<small>${banner.status === "active" ? "Vence" : "Vigencia"} ${escapeHtml(formatAdminDate(banner.expires_at))}</small>` : ""}
              ${action}
            </div>
          </article>
        `;
      }).join("");
      sectionContainer.innerHTML = `
        <div class="admin-section-heading"><div><p class="eyebrow">ESPACIOS PUBLICITARIOS</p><h3>Banners superdestacados</h3><p>Confirma pagos, carga el diseño cuadrado y aprueba la publicación. El período comienza al aprobarse; los banners de Administración no requieren pago.</p></div><span class="admin-section-count">${banners.length} campañas</span></div>
        <form class="admin-form-card admin-superfeatured-create-form" id="admin-superfeatured-banner-create-form">
          <h4>Publicar banner de Administración</h4>
          <p class="form-help">Este espacio es gratuito y queda visible solo después de cargar y aprobar el diseño.</p>
          <label>Título<input name="title" type="text" maxlength="120" required /></label>
          <label>Información del banner<textarea name="brief" maxlength="1000" rows="2" placeholder="Mensaje principal (opcional)"></textarea></label>
          <label>Enlace al hacer clic (opcional)<input name="target_url" type="url" maxlength="2048" placeholder="https://ejemplo.cl" /></label>
          <label>Días de publicación<input name="duration_days" type="number" min="1" max="3650" step="1" required /></label>
          <p class="login-error" role="alert"></p>
          <button class="save-map-button" type="submit">Crear banner propio</button>
        </form>
        <div class="admin-record-list">${bannerRows || '<div class="admin-empty-state"><strong>No hay solicitudes ni banners superdestacados.</strong></div>'}</div>
        <p class="admin-form-hint">Archivos de hasta ${Math.floor(maxFileSize / (1024 * 1024))} MB · imagen 1:1 obligatoria.</p>
      `;
    } else if (section === "pricing") {
      const { prices, site_mode: currentSiteMode } = await loadAdminPricing();
      const currency = new Intl.NumberFormat("es-CL", { style: "currency", currency: "CLP", maximumFractionDigits: 0 });
      sectionContainer.innerHTML = `
        <div class="admin-section-heading"><div><p class="eyebrow">PRECIOS Y PLANES</p><h3>Configurar precios</h3><p>Los nuevos precios solo afectan solicitudes futuras. Los pagos confirmados conservan su monto histórico.</p></div></div>
        <form class="admin-form-card" id="admin-site-mode-form">
          <fieldset class="admin-site-mode-setting">
            <legend>Modo del sitio web</legend>
            <label><input type="radio" name="site_mode" value="free" ${currentSiteMode === "free" ? "checked" : ""} /> Sitio web a modo Gratuito</label>
            <label><input type="radio" name="site_mode" value="paid" ${currentSiteMode === "paid" ? "checked" : ""} /> Sitio web a Modo de Pago</label>
            <p class="form-help">Gratuito: cada cuenta administra una publicación y no se generan cobros. De pago: se elige un plan y sus cupos y precios se aplican al registro.</p>
          </fieldset>
          <p class="login-error" role="alert"></p>
          <button class="save-map-button" type="submit">Guardar modo del sitio</button>
        </form>
        <form class="admin-form-card" id="admin-pricing-form">
          <div class="admin-price-list">${prices.map((price) => `
            <label class="admin-price-row">
              <span><strong>${price.price_type === "plan" ? `Plan ${escapeHtml(price.plan_name || "")}` : price.price_type === "featured_monthly" ? "Destacado mensual por publicación" : price.price_type === "superfeatured_banner_day" ? "Contenido dinámico prioritario" : `Destacado por ${price.duration_days} días`}</strong><small>${price.price_type === "superfeatured_banner_day" ? "Precio diario de publicación" : `${price.duration_days} días`} · actual ${currency.format(price.amount_clp)}</small></span>
              <input type="number" min="0" max="100000000" step="1" required value="${price.amount_clp}"
                data-price-type="${escapeHtml(price.price_type)}" data-plan-id="${escapeHtml(price.plan_id)}" data-duration-days="${price.duration_days}" />
            </label>`).join("")}</div>
          <p class="login-error" role="alert"></p>
            <button class="save-map-button" type="submit">Guardar precios</button>
        </form>
      `;
    } else if (section === "map") {
      sectionContainer.innerHTML = `
        <div class="admin-section-heading"><div><p class="eyebrow">UBICACIÓN DEL SITIO</p><h3>Punto del mapa</h3><p>Este punto se usa como referencia global del directorio.</p></div></div>
        <div class="map-picker" id="map-picker" aria-label="Selector del punto de referencia en Google Maps"></div>
        <p class="map-picker-status" id="map-picker-status" role="status"></p>
        <div class="map-coordinate-fields">
          <label>Latitud<input id="map-latitude" type="number" step="any" min="-90" max="90" value="${homeMapReference.latitude}" /></label>
          <label>Longitud<input id="map-longitude" type="number" step="any" min="-180" max="180" value="${homeMapReference.longitude}" /></label>
        </div>
        <button class="save-map-button map-save-button" type="button" data-action="save-map-reference">Guardar punto para todo el sitio</button>
      `;
      await initializeMapPicker();
    }
  } catch (error) {
    sectionContainer.innerHTML = `<div class="admin-empty-state admin-error-state"><span>!</span><strong>No se pudo cargar esta sección</strong><small>${escapeHtml(error.message)}</small></div>`;
  }
}

async function initializeMapPicker() {
  const mapElement = document.querySelector("#map-picker");
  const statusElement = document.querySelector("#map-picker-status");
  const latitudeInput = document.querySelector("#map-latitude");
  const longitudeInput = document.querySelector("#map-longitude");
  if (!mapElement || !statusElement) return;

  adminMapReferenceMap?.remove();
  adminMapReferenceMap = null;
  adminMapReferenceMarker = null;

  try {
    const leaflet = await loadLeaflet();
    const center = [homeMapReference.latitude, homeMapReference.longitude];
    adminMapReferenceMap = leaflet.map(mapElement, {
      scrollWheelZoom: true,
      zoomControl: true
    }).setView(center, Math.max(homeMapReference.zoom, 15));

    const satelliteLayer = leaflet.tileLayer(SATELLITE_TILE_URL, {
      maxZoom: 19,
      attribution: "Tiles &copy; Esri"
    });
    const streetLayer = leaflet.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    });
    satelliteLayer.addTo(adminMapReferenceMap);
    leaflet.control.layers(
      { "Satélite": satelliteLayer, "Calles": streetLayer },
      null,
      { collapsed: false, position: "topright" }
    ).addTo(adminMapReferenceMap);

    adminMapReferenceMarker = leaflet.marker(center, {
      draggable: true,
      title: "Punto de referencia del sitio"
    }).addTo(adminMapReferenceMap);

    const updatePoint = (position) => {
      const latitude = Number(position.lat);
      const longitude = Number(position.lng);
      adminMapReferenceMarker.setLatLng([latitude, longitude]);
      latitudeInput.value = latitude.toFixed(8);
      longitudeInput.value = longitude.toFixed(8);
      statusElement.textContent = "Punto seleccionado. Guarda para actualizar el mapa de todo el sitio.";
    };

    adminMapReferenceMap.on("click", (event) => updatePoint(event.latlng));
    adminMapReferenceMarker.on("dragend", () => updatePoint(adminMapReferenceMarker.getLatLng()));
    statusElement.textContent = "Haz clic en el mapa o arrastra el pin para elegir el punto global.";
    window.requestAnimationFrame(() => adminMapReferenceMap.invalidateSize());
  } catch (error) {
    statusElement.textContent = `No se pudo cargar el mapa satélite. Revisa tu conexión a internet. ${error.message}`;
  }
}

async function initializePublicationLocationPicker() {
  const mapElement = document.querySelector("#publication-map-picker");
  const statusElement = document.querySelector("#publication-map-status");
  if (!mapElement || !statusElement) return;

  publicationLocationMap?.remove();
  publicationLocationMap = null;
  publicationLocationMarker = null;

  try {
    const leaflet = await loadLeaflet();
    const center = [homeMapReference.latitude, homeMapReference.longitude];
    publicationLocationMap = leaflet.map(mapElement, { scrollWheelZoom: true }).setView(
      center,
      Math.max(homeMapReference.zoom, 16)
    );
    const satelliteLayer = leaflet.tileLayer(SATELLITE_TILE_URL, {
      maxZoom: 19,
      attribution: "Tiles &copy; Esri"
    });
    const streetLayer = leaflet.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    });
    satelliteLayer.addTo(publicationLocationMap);
    leaflet.control.layers({ "Satélite": satelliteLayer, "Calles": streetLayer }).addTo(publicationLocationMap);
    publicationLocationMap.on("click", (event) => setPublicationLocation(event.latlng, false));
    statusElement.textContent = "Haz clic en el mapa o arrastra el marcador para elegir la ubicación.";
    const latitudeInput = document.querySelector("#publication-latitude");
    const longitudeInput = document.querySelector("#publication-longitude");
    const latitude = Number(latitudeInput?.value);
    const longitude = Number(longitudeInput?.value);
    if (latitudeInput?.value.trim() && longitudeInput?.value.trim()
      && Number.isFinite(latitude) && Number.isFinite(longitude)) {
      setPublicationLocation({ lat: latitude, lng: longitude }, false);
    }
  } catch (error) {
    statusElement.textContent = `No se pudo cargar el mapa. Revisa tu conexión a internet. ${error.message}`;
  }
}

function setPublicationLocation(position, panMap) {
  const latitude = Number(position.lat);
  const longitude = Number(position.lng);
  document.querySelector("#publication-latitude").value = latitude.toFixed(8);
  document.querySelector("#publication-longitude").value = longitude.toFixed(8);
  if (!publicationLocationMap || !window.L) return;
  if (!publicationLocationMarker) {
    publicationLocationMarker = window.L.marker([latitude, longitude], { draggable: true }).addTo(publicationLocationMap);
    publicationLocationMarker.on("dragend", () => setPublicationLocation(publicationLocationMarker.getLatLng(), false));
  } else {
    publicationLocationMarker.setLatLng([latitude, longitude]);
  }
  if (panMap) publicationLocationMap.panTo([latitude, longitude]);
  const statusElement = document.querySelector("#publication-map-status");
  if (statusElement) statusElement.textContent = "Ubicación seleccionada. Puedes arrastrar el marcador para ajustar el punto.";
}

function updatePublicationMarkerFromInputs() {
  const latitudeInput = document.querySelector("#publication-latitude");
  const longitudeInput = document.querySelector("#publication-longitude");
  if (!latitudeInput?.value.trim() || !longitudeInput?.value.trim()) return;
  const latitude = Number(latitudeInput.value);
  const longitude = Number(longitudeInput.value);
  if (
    !Number.isFinite(latitude) || latitude < -90 || latitude > 90
    || !Number.isFinite(longitude) || longitude < -180 || longitude > 180
  ) return;
  setPublicationLocation({ lat: latitude, lng: longitude }, true);
}

async function persistMapReference() {
  const latitude = Number(document.querySelector("#map-latitude").value);
  const longitude = Number(document.querySelector("#map-longitude").value);
  if (!Number.isFinite(latitude) || latitude < -90 || latitude > 90) {
    showToast("La latitud debe estar entre -90 y 90.");
    return;
  }
  if (!Number.isFinite(longitude) || longitude < -180 || longitude > 180) {
    showToast("La longitud debe estar entre -180 y 180.");
    return;
  }

  try {
    mapReference = await saveMapReference({
      latitude,
      longitude,
      zoom: 17,
      map_type: "satellite"
    });
    updateMapView(mapReference, { updateHome: true });
    showToast("Punto de referencia guardado para todo el sitio.");
  } catch (error) {
    showToast(error.message);
  }
}

function renderAccountDialog(
  screen = "welcome",
  selectedPlan = "",
  googleIdentity = null,
  googleDraft = {},
  registrationError = ""
) {
  disposeShopLocationMap();
  dialog.querySelector("#dialog-mascot")?.remove();
  dialog.classList.remove("shop-dialog");
  dialog.dataset.dialogView = "account";
  dialog.classList.toggle("admin-dialog", screen === "admin" || screen === "client-account");
  if (screen === "welcome") {
    dialogContent.innerHTML = `
      <button class="dialog-close" type="button" data-action="close-dialog" aria-label="Cerrar">×</button>
      <p class="eyebrow">PORTAL DE COMERCIOS</p>
      <h2 id="dialog-title">Tu negocio también<br />tiene un lugar aquí.</h2>
      <p class="dialog-copy">Elige cómo quieres continuar con tu cuenta de Ciudad.</p>
      <button class="role-option" type="button" data-action="register"><span class="role-icon">✦</span><span><strong>Crear cuenta comercial</strong><small>Registra tu local y prepara tu publicación</small></span><span class="role-arrow">→</span></button>
      <button class="role-option" type="button" data-screen="owner"><span class="role-icon">↗</span><span><strong>Soy dueño de un local</strong><small>Publica y administra tu propio espacio</small></span><span class="role-arrow">→</span></button>
      <button class="role-option" type="button" data-screen="admin"><span class="role-icon admin-icon">⌘</span><span><strong>Administración</strong><small>Usuarios, categorías, planes y pagos</small></span><span class="role-arrow">→</span></button>
      <p class="prototype-note"><span>ⓘ</span> El acceso y los permisos dependen de la cuenta autenticada.</p>
    `;
  } else if (screen === "owner") {
    dialogContent.innerHTML = siteMode === "free"
      ? `
        <button class="dialog-close" type="button" data-action="back-dialog" aria-label="Volver">←</button>
        <p class="eyebrow">ESPACIO PARA TU NEGOCIO</p>
        <h2 id="dialog-title">Haz que te<br />encuentren.</h2>
        <p class="dialog-copy">El registro es gratuito. Cada cuenta puede administrar una publicación, sin cobros asociados.</p>
        <button class="save-map-button" type="button" data-action="register">Crear cuenta gratuita</button>
      `
      : `
        <button class="dialog-close" type="button" data-action="back-dialog" aria-label="Volver">←</button>
        <p class="eyebrow">ESPACIO PARA TU NEGOCIO</p>
        <h2 id="dialog-title">Haz que te<br />encuentren.</h2>
        <p class="dialog-copy">Elige un plan para publicar tu local. Después podrás completar tu ficha, fotos, ubicación y contacto.</p>
        <div class="plan-list">
          ${availablePlans.map((plan) => `
            <button class="plan-card" type="button" data-plan="${escapeHtml(plan.id)}">
              <span><strong>${escapeHtml(plan.name)}</strong><small>${escapeHtml(plan.description)}</small></span>
              <b>${new Intl.NumberFormat("es-CL", { style: "currency", currency: "CLP", maximumFractionDigits: 0 }).format(plan.amount_clp)}<small> / mes</small></b>
            </button>
          `).join("")}
        </div>
        <p class="prototype-note"><span>ⓘ</span> La membresía comienza al registrar el pago. No hay cobro en línea integrado.</p>
      `;
  } else if (screen === "admin") {
    dialogContent.innerHTML = `
      <div class="admin-dashboard">
        <header class="admin-dashboard-header">
          <div><p class="eyebrow">CIUDAD · PANEL PRIVADO</p><h2 id="dialog-title">Administración</h2><p>Gestiona el directorio desde un solo lugar.</p></div>
          <div class="admin-header-actions"><button class="admin-signout" type="button" data-action="logout">Cerrar sesión</button><button class="dialog-close" type="button" data-action="close-dialog" aria-label="Cerrar">×</button></div>
        </header>
        <div class="admin-stats admin-overview">
          <div><strong>${selectedPlan.categories}</strong><span>Categorías</span></div>
          <div><strong>${selectedPlan.businesses}</strong><span>Publicaciones</span></div>
          <div><strong>${selectedPlan.users}</strong><span>Clientes</span></div>
          <div><strong>${selectedPlan.payments}</strong><span>Pagos</span></div>
        </div>
        <div class="admin-workspace">
          <nav class="admin-navigation" aria-label="Secciones de administración">
            <button type="button" data-admin-section="categories"><span>▦</span>Categorías</button>
            <button type="button" data-admin-section="publications"><span>▤</span>Publicaciones</button>
            <button type="button" data-admin-section="clients"><span>♙</span>Clientes</button>
            <button type="button" data-admin-section="payments"><span>$</span>Pagos</button>
            <button type="button" data-admin-section="featured"><span>✦</span>Destacados</button>
            <button type="button" data-admin-section="motion-media"><span>▶</span>Contenido dinámico</button>
            <button type="button" data-admin-section="site-popups"><span>▣</span>Popup</button>
            <button type="button" data-admin-section="pricing"><span>◆</span>Precios</button>
            <button type="button" data-admin-section="map"><span>⌖</span>Mapa</button>
          </nav>
          <section class="admin-section-content" id="admin-section-content" aria-live="polite"></section>
        </div>
        <p class="admin-footer-note">Datos conectados a SQLite · Parral, Región del Maule</p>
      </div>
    `;
  } else if (screen === "client-account") {
    dialogContent.innerHTML = renderClientAccountSection(selectedPlan);
  } else if (screen === "admin-login") {
    dialogContent.innerHTML = `
      <button class="dialog-close" type="button" data-action="close-dialog" aria-label="Cerrar">×</button>
      <p class="eyebrow">INGRESO A CUENTAS</p>
      <h2 id="dialog-title">Inicia sesión<br />para continuar.</h2>
      <p class="dialog-copy">Ingresa con tu cuenta comercial registrada o con la cuenta de administrador asignada.</p>
      <form class="local-login-form" id="local-login-form">
        <label>Correo electrónico<input name="email" type="email" autocomplete="username" required /></label>
        <label>Contraseña<input name="password" type="password" autocomplete="current-password" required /></label>
        <button class="forgot-password-link" type="button" data-action="forgot-password">¿Olvidaste tu contraseña?</button>
        <button class="forgot-password-link" type="button" data-action="register">¿Aún no tienes cuenta comercial? Regístrate</button>
        <p class="login-error" role="alert">${selectedPlan ? escapeHtml(selectedPlan) : ""}</p>
        <button class="save-map-button" type="submit" data-action="login-submit">Ingresar</button>
        <button class="google-button" type="button" data-action="google-login"><span class="google-mark" aria-hidden="true">G</span>Ingresar con Google</button>
      </form>
    `;
  } else if (screen === "register") {
    dialogContent.innerHTML = `
      <button class="dialog-close" type="button" data-action="close-dialog" aria-label="Cerrar">×</button>
      <p class="eyebrow">REGISTRO COMERCIAL</p>
      <h2 id="dialog-title">Publica tu comercio en Ciudad.</h2>
      <p class="dialog-copy">${siteMode === "free"
        ? "Crea tu cuenta gratis. Cada cuenta puede administrar una publicación y no tendrá cobros asociados."
        : "Crea tu cuenta y elige el plan mensual. La publicación se habilita cuando Administración registre el pago recibido."}</p>
      <form class="local-login-form" id="publisher-registration-form" data-google-registration="${googleIdentity ? "true" : "false"}">
        <label>Nombre completo<input name="full_name" type="text" maxlength="120" autocomplete="name" value="${escapeHtml(googleDraft.full_name || googleIdentity?.full_name || "")}" required /></label>
        <label>Correo electrónico<input name="email" type="email" maxlength="254" autocomplete="email" value="${escapeHtml(googleIdentity?.email || "")}" ${googleIdentity ? "readonly" : ""} required /></label>
        <label>Teléfono (opcional)<input name="phone" type="tel" maxlength="40" autocomplete="tel" placeholder="+56 9 ..." value="${escapeHtml(googleDraft.phone || "")}" /></label>
        <label>Dirección (opcional)<input name="address" type="text" maxlength="255" autocomplete="street-address" placeholder="Calle, número y comuna" value="${escapeHtml(googleDraft.address || "")}" /></label>
        ${siteMode === "free"
          ? '<input type="hidden" name="plan_id" value="" /><input type="hidden" name="featured_slots" value="0" /><p class="form-help">Modo Gratuito · 1 publicación por cuenta · sin pagos ni extras cobrables.</p>'
          : renderPlanFeaturedChoices(availablePlans, {
          selectedPlanId: selectedPlan || googleDraft.plan_id || "",
          featuredSlots: Number(googleDraft.featured_slots) || 0,
          featuredUnitPrice: featuredPricePerPublication
        })}
        ${siteMode === "paid" ? `<details class="superfeatured-registration-offer">
          <summary>Agregar un banner superdestacado (opcional)</summary>
          <p class="form-help">Espacio en Parral en movimiento por ${new Intl.NumberFormat("es-CL", { style: "currency", currency: "CLP", maximumFractionDigits: 0 }).format(superfeaturedBannerDailyPrice)} al día. Después del pago puedes subir tu diseño o solicitar que Administración lo prepare; se publicará tras su aprobación.</p>
          <label>Días de publicación (0 si no lo deseas)<input name="superfeatured_banner_days" type="number" min="0" max="3650" step="1" value="${escapeHtml(googleDraft.superfeatured_banner_days || "0")}" /></label>
          <label>¿Qué quieres promocionar?<input name="superfeatured_banner_title" type="text" maxlength="120" value="${escapeHtml(googleDraft.superfeatured_banner_title || "")}" /></label>
          <label>¿Quién prepara el banner?
            <select name="superfeatured_banner_content_mode">
              <option value="admin" ${googleDraft.superfeatured_banner_content_mode === "customer" ? "" : "selected"}>Administración diseña el banner</option>
              <option value="customer" ${googleDraft.superfeatured_banner_content_mode === "customer" ? "selected" : ""}>Yo subiré el diseño</option>
            </select>
          </label>
          <label>Información para el diseño (si lo prepara Administración)<textarea name="superfeatured_banner_brief" maxlength="1000" rows="3" placeholder="Texto, contacto, producto o mensaje principal">${escapeHtml(googleDraft.superfeatured_banner_brief || "")}</textarea></label>
          <label>Enlace al hacer clic (opcional)<input name="superfeatured_banner_target_url" type="url" maxlength="2048" placeholder="https://ejemplo.cl" value="${escapeHtml(googleDraft.superfeatured_banner_target_url || "")}" /></label>
          <p class="form-help" data-superfeatured-banner-quote data-daily-rate="${superfeaturedBannerDailyPrice}">Selecciona los días para calcular el total.</p>
        </details>` : ""}
        ${googleIdentity
          ? '<p class="form-help">Tu correo fue verificado con Google; no necesitas crear una contraseña.</p>'
          : `<label>Contraseña<input name="password" type="password" minlength="${PASSWORD_MIN_LENGTH}" maxlength="${PASSWORD_MAX_LENGTH}" autocomplete="new-password" required /></label><p class="form-help">Usa entre ${PASSWORD_MIN_LENGTH} y ${PASSWORD_MAX_LENGTH} caracteres. Esta será la clave de acceso a tu cuenta comercial.</p>`}
        ${googleIdentity ? "" : '<button class="google-button" type="button" data-action="google-register"><span class="google-mark" aria-hidden="true">G</span>Continuar con Google</button>'}
        <p class="login-error" id="registration-error" role="alert">${escapeHtml(registrationError)}</p>
        <button class="save-map-button" type="submit">${googleIdentity ? "Crear cuenta comercial" : siteMode === "free" ? "Crear cuenta gratuita" : "Crear cuenta y continuar"}</button>
      </form>
      <button class="forgot-password-link" type="button" data-action="back-login">Ya tengo una cuenta</button>
    `;
  } else if (screen === "password-reset-request") {
    dialogContent.innerHTML = `
      <button class="dialog-close" type="button" data-action="close-dialog" aria-label="Cerrar">×</button>
      <p class="eyebrow">RECUPERAR CUENTA</p>
      <h2 id="dialog-title">Restablece tu contraseña.</h2>
      <p class="dialog-copy">Ingresa el correo asociado a tu cuenta y te enviaremos un enlace temporal.</p>
      <form class="local-login-form" id="password-reset-request-form">
        <label>Correo electrónico<input name="email" type="email" autocomplete="email" required /></label>
        <p class="login-error" id="password-reset-error" role="alert"></p>
        <p class="password-reset-message" id="password-reset-message" aria-live="polite"></p>
        <button class="save-map-button" type="submit">Enviar enlace de recuperación</button>
      </form>
      <button class="forgot-password-link" type="button" data-action="back-login">Volver a ingresar</button>
    `;
  } else if (screen === "password-reset-confirm") {
    dialogContent.innerHTML = `
      <button class="dialog-close" type="button" data-action="close-dialog" aria-label="Cerrar">×</button>
      <p class="eyebrow">NUEVA CONTRASEÑA</p>
      <h2 id="dialog-title">Crea una clave nueva.</h2>
      <p class="dialog-copy">El enlace es de un solo uso y vence a los 30 minutos.</p>
      <form class="local-login-form" id="password-reset-confirm-form">
        <input name="token" type="hidden" value="${escapeHtml(selectedPlan)}" />
        <label>Nueva contraseña<input name="password" type="password" minlength="${PASSWORD_MIN_LENGTH}" maxlength="${PASSWORD_MAX_LENGTH}" autocomplete="new-password" required /></label>
        <label>Confirma la contraseña<input name="password_confirmation" type="password" minlength="${PASSWORD_MIN_LENGTH}" maxlength="${PASSWORD_MAX_LENGTH}" autocomplete="new-password" required /></label>
        <p class="form-help">La contraseña debe tener entre ${PASSWORD_MIN_LENGTH} y ${PASSWORD_MAX_LENGTH} caracteres.</p>
        <p class="login-error" id="password-reset-error" role="alert"></p>
        <button class="save-map-button" type="submit">Guardar contraseña</button>
      </form>
    `;
  } else if (screen === "access-denied") {
    dialogContent.innerHTML = `
      <button class="dialog-close" type="button" data-action="close-dialog" aria-label="Cerrar">×</button>
      <p class="eyebrow">ACCESO RESTRINGIDO</p>
      <h2 id="dialog-title">Esta cuenta no es administradora.</h2>
      <p class="dialog-copy">La cuenta inició sesión, pero no tiene rol de administrador. Asigna el permiso con <code>py scripts\\create_local_admin.py</code>.</p>
    `;
  } else if (screen === "configuration") {
    dialogContent.innerHTML = `
      <button class="dialog-close" type="button" data-action="close-dialog" aria-label="Cerrar">×</button>
      <p class="eyebrow">BASE LOCAL DESCONECTADA</p>
      <h2 id="dialog-title">Inicia el servidor de Ciudad.</h2>
      <p class="dialog-copy">Inicia el servidor local con <code>py server.py</code> para conectar la aplicación con SQLite.</p>
    `;
  } else if (screen === "admin-error") {
    dialogContent.innerHTML = `
      <button class="dialog-close" type="button" data-action="close-dialog" aria-label="Cerrar">×</button>
      <p class="eyebrow">NO SE PUDO CARGAR EL PANEL</p>
      <h2 id="dialog-title">Error de conexión</h2>
      <p class="dialog-copy">${escapeHtml(selectedPlan)}</p>
    `;
  } else {
    dialogContent.innerHTML = `
      <button class="dialog-close" type="button" data-action="close-dialog" aria-label="Cerrar">×</button>
      <p class="eyebrow">PANTALLA NO DISPONIBLE</p>
      <h2 id="dialog-title">No se pudo abrir esta sección.</h2>
      <p class="dialog-copy">Intenta de nuevo desde el menú principal.</p>
    `;
  }
  if (!dialog.open) dialog.showModal();
}

let dragStartX = 0;
let dragStartScroll = 0;
let dragged = false;

categoryCarousel.addEventListener("pointerdown", (event) => {
  categoryAutoplayPausedUntil = Date.now() + 4000;
  if (event.pointerType !== "mouse" || event.button !== 0) return;
  dragStartX = event.clientX;
  dragStartScroll = categoryCarousel.scrollLeft;
  dragged = false;
  categoryCarousel.classList.add("is-dragging");
});

window.addEventListener("pointermove", (event) => {
  if (!categoryCarousel.classList.contains("is-dragging")) return;
  const difference = event.clientX - dragStartX;
  if (Math.abs(difference) > 4) dragged = true;
  categoryCarousel.scrollLeft = dragStartScroll - difference;
});

window.addEventListener("pointerup", () => {
  categoryCarousel.classList.remove("is-dragging");
  if (dragged) window.setTimeout(() => { dragged = false; }, 0);
});

categoryCarousel.addEventListener("click", (event) => {
  const categoryButton = event.target.closest("[data-category]");
  if (!categoryButton) return;
  if (dragged) {
    event.preventDefault();
    event.stopPropagation();
    dragged = false;
    return;
  }
  selectCategory(categoryButton.dataset.category);
});

document.querySelectorAll("[data-scroll]").forEach((button) => {
  button.addEventListener("click", () => {
    categoryAutoplayPausedUntil = Date.now() + 4000;
    const direction = button.dataset.scroll === "right" ? 1 : -1;
    categoryCarousel.scrollBy({ left: direction * categoryCarousel.clientWidth * 0.72, behavior: "smooth" });
  });
});

newsCarousel.addEventListener("click", (event) => {
  const retryButton = event.target.closest('[data-action="retry-news"]');
  if (retryButton) {
    void loadNews();
    return;
  }
  const newsButton = event.target.closest("[data-news-id]");
  if (newsButton) openNewsDetail(newsButton.dataset.newsId);
});

newsDialogContent.addEventListener("click", (event) => {
  if (event.target.closest('[data-action="close-news"]')) newsDialog.close();
});

newsDialog.addEventListener("click", (event) => {
  if (event.target === newsDialog) newsDialog.close();
});

termsInfoButton.addEventListener("click", () => {
  termsDialog.showModal();
  termsDialog.querySelector('[data-action="close-terms"]').focus();
});

termsDialog.addEventListener("click", (event) => {
  if (event.target.closest('[data-action="close-terms"]') || event.target === termsDialog) {
    termsDialog.close();
  }
});

termsDialog.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    event.preventDefault();
    termsDialog.close();
  }
});

sitePopupDialog.addEventListener("click", (event) => {
  if (event.target.closest("[data-site-popup-previous]")) {
    moveSitePopup(-1);
  } else if (event.target.closest("[data-site-popup-next]")) {
    moveSitePopup(1);
  } else if (event.target.closest("[data-site-popup-close]")) {
    sitePopupDialog.close();
  } else if (event.target === sitePopupDialog) {
    sitePopupDialog.close();
  }
});

sitePopupDialog.addEventListener("close", () => {
  window.clearInterval(sitePopupTimer);
  sitePopupTimer = 0;
});

document.querySelectorAll("[data-news-scroll]").forEach((button) => {
  button.addEventListener("click", () => {
    const direction = button.dataset.newsScroll === "right" ? 1 : -1;
    newsCarousel.scrollBy({ left: direction * newsCarousel.clientWidth * 0.72, behavior: "smooth" });
  });
});

featuredCarousel.addEventListener("click", (event) => {
  const featuredButton = event.target.closest("[data-featured-shop]");
  if (featuredButton) {
    selectShop(featuredButton.dataset.featuredShop);
    return;
  }
  const eventFlashButton = event.target.closest("[data-event-flash]");
  const post = eventFlashPosts.find((item) => item.id === eventFlashButton?.dataset.eventFlash);
  if (post) {
    dialog.dataset.dialogView = "event-flash";
    dialog.classList.remove("shop-dialog", "is-lightbox");
    dialogContent.innerHTML = `
      <button class="dialog-close" type="button" data-action="close-dialog" aria-label="Cerrar">×</button>
      <p class="eyebrow">EVENTOFLASH · PUBLICACIÓN ESPECIAL</p>
      <h2 id="dialog-title">${escapeHtml(post.title)}</h2>
      ${post.imageUrl ? `<img class="event-flash-detail-image" src="${escapeHtml(safeUrl(post.imageUrl))}" alt="" />` : ""}
      <p class="dialog-copy">${escapeHtml(post.body)}</p>
      <p class="form-help">Publicación gratuita · disponible por tiempo limitado</p>
      ${post.targetUrl ? `<a class="save-map-button event-flash-target" href="${escapeHtml(safeUrl(post.targetUrl))}" target="_blank" rel="noopener noreferrer">Ver evento</a>` : ""}
    `;
    if (!dialog.open) dialog.showModal();
  }
});

document.querySelectorAll("[data-featured-scroll]").forEach((button) => {
  button.addEventListener("click", () => {
    const direction = button.dataset.featuredScroll === "right" ? 1 : -1;
    featuredCarousel.scrollBy({
      left: direction * featuredCarousel.clientWidth * 0.72,
      behavior: "smooth"
    });
  });
});

explorePanel.addEventListener("click", (event) => {
  if (event.target.closest('[data-action="back-category"]')) {
    state.shopId = null;
    renderPanel();
    return;
  }

  if (event.target.closest('[data-action="back-categories"]')) {
    state.categoryId = null;
    state.shopId = null;
    renderCategories();
    renderPanel();
    return;
  }

  const shopButton = event.target.closest("[data-shop]");
  if (shopButton) {
    selectShop(shopButton.dataset.shop);
    return;
  }

  const photoButton = event.target.closest("[data-photo]");
  if (photoButton) {
    state.photoIndex = Number(photoButton.dataset.photo);
    renderLightbox();
    return;
  }

});

function renderLightbox() {
  const shop = getSelectedShop();
  if (!shop) return;
  disposeShopLocationMap();
  state.lightboxPointerStartX = null;
  dialog.querySelector("#dialog-mascot")?.remove();
  window.clearTimeout(mascotSequenceTimer);
  mascotSequenceId += 1;
  dialog.classList.add("shop-dialog");
  dialog.classList.add("is-lightbox");
  dialog.dataset.dialogView = "shop-lightbox";
  dialogContent.innerHTML = `
    <h2 class="visually-hidden" id="dialog-title">Galería de fotos de ${escapeHtml(shop.name)}</h2>
    <button class="dialog-close lightbox-close" type="button" data-action="close-gallery" aria-label="Volver a la ficha">×</button>
    <button class="lightbox-nav lightbox-prev" type="button" data-action="photo-prev" aria-label="Foto anterior">‹</button>
    <img class="lightbox-image" src="${escapeHtml(safeUrl(shop.photos[state.photoIndex]))}" alt="${escapeHtml(`${shop.name}, foto ${state.photoIndex + 1}`)}" fetchpriority="high" decoding="async" draggable="false" />
    <button class="lightbox-nav lightbox-next" type="button" data-action="photo-next" aria-label="Foto siguiente">›</button>
    <p class="lightbox-caption">${escapeHtml(shop.name)} · ${state.photoIndex + 1} / ${shop.photos.length}</p>
  `;
  if (!dialog.open) dialog.showModal();
}

function moveLightboxPhoto(direction) {
  const shop = getSelectedShop();
  if (!shop || !shop.photos.length) return;
  state.photoIndex = (state.photoIndex + direction + shop.photos.length) % shop.photos.length;
  const image = dialogContent.querySelector(".lightbox-image");
  const caption = dialogContent.querySelector(".lightbox-caption");
  if (!image || !caption) return;
  image.src = safeUrl(shop.photos[state.photoIndex]);
  image.alt = `${shop.name}, foto ${state.photoIndex + 1}`;
  caption.textContent = `${shop.name} · ${state.photoIndex + 1} / ${shop.photos.length}`;
}

dialogContent.addEventListener("pointerdown", (event) => {
  const image = event.target.closest(".lightbox-image");
  if (!image) return;
  state.lightboxPointerStartX = event.clientX;
  image.setPointerCapture(event.pointerId);
});

dialogContent.addEventListener("pointerup", (event) => {
  const startX = state.lightboxPointerStartX;
  state.lightboxPointerStartX = null;
  if (startX === null || dialog.dataset.dialogView !== "shop-lightbox") return;
  const distance = event.clientX - startX;
  if (Math.abs(distance) >= 48) moveLightboxPhoto(distance < 0 ? 1 : -1);
});

dialogContent.addEventListener("pointercancel", () => {
  state.lightboxPointerStartX = null;
});

searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const query = normalizeSearch(searchInput.value);
  closeSearchSuggestions();
  if (!query) return;
  const shop = shops.find((item) =>
    normalizeSearch(`${item.name} ${item.category} ${item.description}`).includes(query)
  );
  if (shop) {
    selectShop(shop.id);
    return;
  }
  const category = categories.find((item) =>
    item.showInExplore !== false && normalizeSearch(item.name).includes(query)
  );
  if (category) {
    selectCategory(category.id);
    return;
  }
  showToast("No encontramos ese comercio. Prueba con otra búsqueda.");
});

searchInput.addEventListener("focus", () => renderSearchSuggestions(searchInput.value));
searchInput.addEventListener("input", () => renderSearchSuggestions(searchInput.value));
searchInput.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    closeSearchSuggestions();
  } else if (event.key === "ArrowDown" && !searchSuggestions.hidden) {
    event.preventDefault();
    searchSuggestions.querySelector(".search-suggestion")?.focus();
  }
});

searchSuggestions.addEventListener("click", (event) => {
  const categoryButton = event.target.closest("[data-search-category]");
  if (categoryButton) {
    const category = categories.find((item) => item.id === categoryButton.dataset.searchCategory);
    if (!category) return;
    searchInput.value = category.name;
    closeSearchSuggestions();
    selectCategory(category.id);
    return;
  }

  const shopButton = event.target.closest("[data-search-shop]");
  if (shopButton) {
    const shop = shops.find((item) => item.id === shopButton.dataset.searchShop);
    if (!shop) return;
    searchInput.value = shop.name;
    closeSearchSuggestions();
    selectShop(shop.id);
  }
});

document.addEventListener("click", (event) => {
  if (!searchForm.contains(event.target)) closeSearchSuggestions();

  const reviewRatingButton = event.target.closest("[data-review-rating]");
  if (reviewRatingButton) {
    const form = reviewRatingButton.closest("[data-business-review-form]");
    const ratingInput = form?.querySelector('input[name="rating"]');
    if (!form || !ratingInput) return;
    const selectedRating = Number(reviewRatingButton.dataset.reviewRating);
    ratingInput.value = String(selectedRating);
    form.querySelectorAll("[data-review-rating]").forEach((button) => {
      const selected = Number(button.dataset.reviewRating) <= selectedRating;
      button.classList.toggle("is-selected", selected);
      button.setAttribute("aria-pressed", String(selected));
    });
    return;
  }

  const allDocksToggle = event.target.closest('[data-action="toggle-all-docks"]');
  if (allDocksToggle) {
    const hiding = !document.body.classList.contains("map-only-mode");
    document.body.classList.toggle("map-only-mode", hiding);
    if (hiding && mapCategoryFilter.hidden) {
      mapCategoryFilter.hidden = false;
      renderMapCategoryFilter();
    } else if (!hiding) {
      mapCategoryFilter.hidden = true;
    }
    renderBusinessMarkers();
    allDocksToggle.setAttribute("aria-expanded", String(!hiding));
    allDocksToggle.querySelector(".all-docks-toggle-label").textContent = hiding
      ? "Mostrar contenido"
      : "Ocultar contenido";
    allDocksToggle.querySelector("[aria-hidden]").textContent = hiding ? "⌃" : "⌄";
    scheduleFooterOverlapUpdate();
    if (!hiding) requestAnimationFrame(layoutMotionMediaLayers);
    return;
  }

  const storyButton = event.target.closest("[data-view-stories]");
  if (storyButton) {
    openStoryViewer(storyButton.dataset.viewStories);
    return;
  }

  if (event.target.closest("[data-story-add]")) {
    if (storyViewer?.canAdd && storyViewer.storiesRemaining > 0) {
      storyViewer.composing = true;
      storyViewer.draftText = "";
      storyViewer.imageFile = null;
      renderStoryViewer();
    }
    return;
  }

  if (event.target.closest("[data-story-back]")) {
    if (storyViewer?.stories.length) {
      storyViewer.composing = false;
      renderStoryViewer();
    }
    return;
  }

  if (event.target.closest("[data-story-remove-image]")) {
    if (storyViewer?.imagePreviewUrl) URL.revokeObjectURL(storyViewer.imagePreviewUrl);
    if (storyViewer) {
      storyViewer.imagePreviewUrl = "";
      storyViewer.imageFile = null;
      renderStoryComposer();
    }
    return;
  }

  if (event.target.closest("[data-story-publish]")) {
    publishBusinessStory();
    return;
  }

  if (event.target.closest("[data-story-close]")) {
    storyViewerDialog.close();
    return;
  }

  if (event.target.closest("[data-story-prev]")) {
    moveStoryViewer(-1);
    return;
  }

  if (event.target.closest("[data-story-next]")) {
    moveStoryViewer(1);
    return;
  }

  const storyDeleteButton = event.target.closest("[data-story-delete], [data-delete-story]");
  if (storyDeleteButton) {
    deleteStory(storyDeleteButton.dataset.storyDelete || storyDeleteButton.dataset.deleteStory);
    return;
  }

  const removePublicationPhoto = event.target.closest("[data-remove-publication-photo]");
  if (removePublicationPhoto) {
    const [photo] = publicationPhotos.splice(Number(removePublicationPhoto.dataset.removePublicationPhoto), 1);
    if (photo) URL.revokeObjectURL(photo.previewUrl);
    renderPublicationPhotoPreview();
    return;
  }

  const removePublicationCover = event.target.closest("[data-remove-publication-cover]");
  if (removePublicationCover) {
    const form = removePublicationCover.closest("form");
    const coverUrlInput = form?.querySelector('input[name="cover_image_url"]');
    const coverFileInput = form?.querySelector("#publication-cover-image");
    if (coverUrlInput) coverUrlInput.value = "";
    if (coverFileInput) {
      coverFileInput.required = true;
      coverFileInput.value = "";
    }
    if (publicationCoverPreviewUrl.startsWith("blob:")) URL.revokeObjectURL(publicationCoverPreviewUrl);
    publicationCoverPreviewUrl = "";
    renderPublicationCoverPreview("");
    return;
  }

  const removePublicationProfile = event.target.closest("[data-remove-publication-profile]");
  if (removePublicationProfile) {
    const form = removePublicationProfile.closest("form");
    const logoUrlInput = form?.querySelector('input[name="logo_url"]');
    const profileFileInput = form?.querySelector("#publication-profile-image");
    const cropControls = form?.querySelector("#publication-profile-crop-controls");
    if (logoUrlInput) logoUrlInput.value = "";
    if (profileFileInput) profileFileInput.value = "";
    if (publicationLogoPreviewUrl.startsWith("blob:")) URL.revokeObjectURL(publicationLogoPreviewUrl);
    publicationLogoPreviewUrl = "";
    publicationProfileCrop = { zoom: 1, horizontal: 50, vertical: 50 };
    if (cropControls) cropControls.hidden = true;
    renderPublicationProfilePreview("");
    return;
  }

  const adminSectionButton = event.target.closest("[data-admin-section]");
  if (adminSectionButton) {
    renderAdminSection(adminSectionButton.dataset.adminSection);
    return;
  }

  const deleteSitePopupButton = event.target.closest("[data-delete-site-popup]");
  if (deleteSitePopupButton) {
    if (!window.confirm("¿Deseas eliminar este popup de la portada?")) return;
    deleteSitePopupButton.disabled = true;
    deleteAdminSitePopup(deleteSitePopupButton.dataset.deleteSitePopup)
      .then(async () => {
        await refreshPortalDirectory();
        await renderAdminSection("site-popups");
        showToast("Popup eliminado de la portada.");
      })
      .catch((error) => {
        deleteSitePopupButton.disabled = false;
        showToast(error.message);
      });
    return;
  }

  const deleteMotionMediaButton = event.target.closest("[data-delete-motion-media]");
  if (deleteMotionMediaButton) {
    if (!window.confirm("¿Deseas eliminar este contenido de la portada?")) return;
    deleteMotionMediaButton.disabled = true;
    deleteAdminMotionMedia(deleteMotionMediaButton.dataset.deleteMotionMedia)
      .then(async () => {
        await refreshPortalDirectory();
        await renderAdminSection("motion-media");
        showToast("Contenido eliminado de Parral en movimiento.");
      })
      .catch((error) => {
        deleteMotionMediaButton.disabled = false;
        showToast(error.message);
      });
    return;
  }

  const confirmFeaturedPublicationsButton = event.target.closest("[data-confirm-featured-publications]");
  if (confirmFeaturedPublicationsButton) {
    confirmAdminFeaturedPublications(
      confirmFeaturedPublicationsButton.dataset.confirmFeaturedPublications,
      { payment_method: "virtual" }
    )
      .then(async () => {
        await refreshPortalDirectory();
        await renderAdminSection("featured");
        showToast("Pago recibido y publicaciones promocionadas por un mes.");
      })
      .catch((error) => showToast(error.message));
    return;
  }

  const confirmSuperfeaturedBannerButton = event.target.closest(
    "[data-confirm-superfeatured-banner]"
  );
  if (confirmSuperfeaturedBannerButton) {
    confirmAdminSuperfeaturedBanner(
      confirmSuperfeaturedBannerButton.dataset.confirmSuperfeaturedBanner,
      { payment_method: "virtual" }
    )
      .then(() => renderAdminSection("motion-media"))
      .then(() => showToast("Pago confirmado. La campaña quedó pendiente de diseño."))
      .catch((error) => showToast(error.message));
    return;
  }

  const approveSuperfeaturedBannerButton = event.target.closest(
    "[data-approve-superfeatured-banner]"
  );
  if (approveSuperfeaturedBannerButton) {
    approveSuperfeaturedBanner(approveSuperfeaturedBannerButton.dataset.approveSuperfeaturedBanner)
      .then(async () => {
        await refreshPortalDirectory();
        await renderAdminSection("motion-media");
        showToast("Banner aprobado y publicado en Parral en movimiento.");
      })
      .catch((error) => showToast(error.message));
    return;
  }

  const toggleAdminCreate = event.target.closest("[data-toggle-admin-create]");
  if (toggleAdminCreate) {
    const section = toggleAdminCreate.dataset.toggleAdminCreate;
    adminCreateMode[section] = !adminCreateMode[section];
    renderAdminSection(section);
    return;
  }

  const createPublicationButton = event.target.closest("[data-create-publication]");
  if (createPublicationButton) {
    publicationOwnerPrefill = createPublicationButton.dataset.createPublication;
    adminPublicationEditId = "";
    adminCreateMode.publications = true;
    renderAdminSection("publications");
    return;
  }

  const editPublicationButton = event.target.closest("[data-edit-publication]");
  if (editPublicationButton) {
    adminPublicationEditId = editPublicationButton.dataset.editPublication;
    renderAdminSection("publications");
    return;
  }

  if (event.target.closest("[data-cancel-publication-edit]")) {
    adminPublicationEditId = "";
    publicationOwnerPrefill = "";
    adminCreateMode.publications = false;
    renderAdminSection("publications");
    return;
  }

  const deletePublicationButton = event.target.closest("[data-delete-publication]");
  if (deletePublicationButton) {
    const publicationId = deletePublicationButton.dataset.deletePublication;
    if (!window.confirm("¿Eliminar definitivamente esta publicación? Desaparecerá del directorio y finalizarán sus promociones Destacadas vigentes.")) return;
    const originalText = deletePublicationButton.textContent;
    deletePublicationButton.disabled = true;
    deleteAdminPublication(publicationId)
      .then(() => {
        adminPublicationEditId = "";
        publicationOwnerPrefill = "";
        adminCreateMode.publications = true;
        adminSummary.businesses = Math.max(0, adminSummary.businesses - 1);
        const stats = dialogContent.querySelector(".admin-overview > div:nth-child(2) strong");
        if (stats) stats.textContent = adminSummary.businesses;
        removePortalBusinesses([publicationId]);
        return renderAdminSection("publications");
      })
      .then(() => showToast("Publicación eliminada y formulario listo para crear otra."))
      .catch((error) => {
        deletePublicationButton.disabled = false;
        deletePublicationButton.textContent = originalText;
        showToast(error.message);
      });
    return;
  }

  const deleteClientButton = event.target.closest("[data-delete-client]");
  if (deleteClientButton) {
    const clientId = deleteClientButton.dataset.deleteClient;
    if (!window.confirm("¿Eliminar esta cuenta? Se bloqueará su acceso y se archivarán sus publicaciones.")) return;
    deleteClientButton.disabled = true;
    loadAdminPublications()
      .then((publications) => {
        const publicationIds = publications
          .filter((publication) => publication.owner_id === clientId && publication.status !== "archived")
          .map((publication) => publication.id);
        return deleteAdminClient(clientId).then(() => publicationIds);
      })
      .then((publicationIds) => {
        adminSummary.users = Math.max(0, adminSummary.users - 1);
        adminSummary.businesses = Math.max(0, adminSummary.businesses - publicationIds.length);
        const stats = dialogContent.querySelector(".admin-overview > div:nth-child(3) strong");
        if (stats) stats.textContent = adminSummary.users;
        const businessStats = dialogContent.querySelector(".admin-overview > div:nth-child(2) strong");
        if (businessStats) businessStats.textContent = adminSummary.businesses;
        removePortalBusinesses(publicationIds);
        return renderAdminSection("clients");
      })
      .then(() => showToast("Cuenta eliminada y acceso deshabilitado."))
      .catch((error) => {
        deleteClientButton.disabled = false;
        showToast(error.message);
      });
    return;
  }

  const editClientPublicationButton = event.target.closest("[data-edit-client-publication]");
  if (editClientPublicationButton) {
    clientPublicationEditId = editClientPublicationButton.dataset.editClientPublication;
    clientPublicationFormOpen = false;
    refreshPublisherAccount().catch((error) => showToast(error.message));
    return;
  }
  if (event.target.closest("[data-cancel-client-publication-edit]")) {
    clientPublicationEditId = "";
    clientPublicationFormOpen = false;
    clearPublicationPhotos();
    renderAccountDialog("client-account", clientAccount);
    return;
  }

  if (event.target.closest("[data-toggle-client-publication]")) {
    clientPublicationEditId = "";
    clientPublicationFormOpen = !clientPublicationFormOpen;
    refreshPublisherAccount().catch((error) => showToast(error.message));
    return;
  }

  const deleteClientPublicationButton = event.target.closest("[data-delete-client-publication]");
  if (deleteClientPublicationButton) {
    const publicationId = deleteClientPublicationButton.dataset.deleteClientPublication;
    if (!window.confirm("¿Deseas eliminar esta publicación? Se liberará el cupo y cualquier promoción Destacada vigente de esta ficha terminará inmediatamente.")) return;
    deleteClientPublicationButton.disabled = true;
    deletePublisherPublication(publicationId)
      .then(() => {
        clientPublicationEditId = "";
        clientPublicationFormOpen = false;
        return refreshPublisherAccount();
      })
      .then(() => showToast("Publicación eliminada. El cupo se liberó; las nuevas publicaciones requieren un plan vigente y cupo disponible."))
      .catch((error) => {
        deleteClientPublicationButton.disabled = false;
        showToast(error.message);
      });
    return;
  }

  const publicationAction = event.target.closest("[data-publication-id][data-publication-status]");
  if (publicationAction) {
    publicationAction.disabled = true;
    updatePublicationStatus(
      publicationAction.dataset.publicationId,
      publicationAction.dataset.publicationStatus
    )
      .then(() => refreshPortalDirectory())
      .then(() => renderAdminSection("publications"))
      .then(() => showToast("Se actualizó el estado de la publicación."))
      .catch((error) => showToast(error.message));
    return;
  }

  const toggleAdminFeaturedButton = event.target.closest("[data-toggle-admin-featured]");
  if (toggleAdminFeaturedButton) {
    const featured = toggleAdminFeaturedButton.dataset.featured === "true";
    toggleAdminFeaturedButton.disabled = true;
    updateAdminPublicationFeatured(
      toggleAdminFeaturedButton.dataset.toggleAdminFeatured,
      !featured
    )
      .then(() => refreshPortalDirectory())
      .then(() => renderAdminSection("publications"))
      .then(() => showToast(featured ? "Publicación retirada de Destacados." : "Publicación destacada en el portal."))
      .catch((error) => {
        toggleAdminFeaturedButton.disabled = false;
        showToast(error.message);
      });
    return;
  }

  const loginButton = event.target.closest('[data-action="login"]');
  if (loginButton) {
    renderAccountDialog("admin-login");
    return;
  }

  if (event.target.closest('[data-action="open-admin-panel"]')) {
    openAdminPanel();
    return;
  }

  if (event.target.closest('[data-action="open-publisher-publications"]')) {
    openPublisherPublications();
    return;
  }

  const accountButton = event.target.closest('[data-action="account"]');
  if (accountButton) {
    renderAccountDialog();
    return;
  }

  const action = event.target.closest("[data-action]")?.dataset.action;
  if (action === "hide-mascot") {
    setMascotDismissed(true);
    return;
  }
  if (action === "show-mascot") {
    setMascotDismissed(false);
    return;
  }
  if (action === "google-login" || action === "google-register") {
    void beginGoogleOAuth(action === "google-login" ? "login" : "register");
    return;
  }
  if (action === "retry-business-reviews") {
    const section = event.target.closest("[data-business-reviews]");
    if (section) void loadBusinessReviewSection(section, true);
    return;
  }
  if (action === "delete-business-review") {
    const button = event.target.closest('[data-action="delete-business-review"]');
    void removeBusinessReview(button.dataset.businessId, button.dataset.reviewId, button);
    return;
  }
  if (action === "close-dialog") {
    if (dialog.dataset.dialogView === "shop") closeShopDialogWithFade();
    else dialog.close();
  }
  if (action === "close-gallery") renderShopDetailDialog();
  if (action === "back-dialog") renderAccountDialog();
  if (action === "back-login") renderAccountDialog("admin-login");
  if (action === "register") {
    hideMascotSign();
    renderAccountDialog("register");
  }
  if (action === "forgot-password") renderAccountDialog("password-reset-request");
  if (action === "save-map-reference") persistMapReference();
  if (action === "logout") {
    signOut()
      .then(() => {
        currentUser = null;
        renderTopbarSession();
        invalidateBusinessReviewSections();
        dialog.close();
        showToast("Sesión local cerrada.");
      })
      .catch((error) => showToast(error.message));
  }

  if (action === "share") {
    const shop = getSelectedShop();
    if (!shop) return;
    const shareData = { title: shop.name, text: shop.description, url: window.location.href };
    if (navigator.share) {
      navigator.share(shareData).catch((error) => {
        if (error.name !== "AbortError") showToast("No pudimos compartir este comercio.");
      });
    } else if (navigator.clipboard) {
      navigator.clipboard.writeText(window.location.href)
        .then(() => showToast("Enlace copiado. ¡Compártelo con quien quieras!"))
        .catch(() => showToast("No pudimos copiar el enlace en este navegador."));
    } else {
      showToast("Comparte este comercio copiando el enlace del navegador.");
    }
  }

  const plan = event.target.closest("[data-plan]");
  if (plan) renderAccountDialog("register", plan.dataset.plan);
});

document.addEventListener("toggle", (event) => {
  const section = event.target.closest("details[data-business-reviews]");
  if (section?.open) void loadBusinessReviewSection(section);
}, true);

document.addEventListener("submit", (event) => {
  const form = event.target.closest("[data-business-review-form]");
  if (!form) return;
  event.preventDefault();
  void submitBusinessReviewForm(form);

  if (action === "photo-prev" || action === "photo-next") {
    moveLightboxPhoto(action === "photo-next" ? 1 : -1);
  }

  const roleScreen = event.target.closest("[data-screen]");
  if (roleScreen) {
    if (roleScreen.dataset.screen === "admin") {
      openAdminPanel();
    } else {
      renderAccountDialog(roleScreen.dataset.screen);
    }
  }
});

mapCategoryFilter.addEventListener("change", (event) => {
  const checkbox = event.target.closest("input[data-map-category]");
  if (!checkbox) return;
  if (checkbox.checked) mapOnlyCategoryIds.add(checkbox.dataset.mapCategory);
  else mapOnlyCategoryIds.delete(checkbox.dataset.mapCategory);
  renderBusinessMarkers();
  if (window.matchMedia("(max-width: 600px)").matches) {
    setMapCategoryFilterCollapsed(true);
  }
});

mapCategoryFilter.addEventListener("click", (event) => {
  const toggle = event.target.closest('[data-action="toggle-map-category-list"]');
  if (!toggle) return;
  setMapCategoryFilterCollapsed(!mapCategoryFilter.classList.contains("is-collapsed"));
});

mapCategoryFilter.addEventListener("pointerdown", (event) => {
  const heading = event.target.closest(".map-category-filter-heading");
  if (!heading || event.target.closest("button") || (event.pointerType === "mouse" && event.button !== 0)) return;
  const bounds = mapCategoryFilter.getBoundingClientRect();
  mapCategoryFilterDrag = {
    pointerId: event.pointerId,
    startX: event.clientX,
    startY: event.clientY,
    left: bounds.left,
    top: bounds.top
  };
  mapCategoryFilter.setPointerCapture(event.pointerId);
  mapCategoryFilter.classList.add("is-dragging");
  event.preventDefault();
});

mapCategoryFilter.addEventListener("pointermove", (event) => {
  if (!mapCategoryFilterDrag || mapCategoryFilterDrag.pointerId !== event.pointerId) return;
  mapCategoryFilter.style.left = `${mapCategoryFilterDrag.left + event.clientX - mapCategoryFilterDrag.startX}px`;
  mapCategoryFilter.style.top = `${mapCategoryFilterDrag.top + event.clientY - mapCategoryFilterDrag.startY}px`;
  mapCategoryFilter.style.right = "auto";
  mapCategoryFilter.style.bottom = "auto";
  clampMapCategoryFilterPosition();
});

mapCategoryFilter.addEventListener("pointerup", (event) => {
  if (mapCategoryFilterDrag?.pointerId !== event.pointerId) return;
  mapCategoryFilterDrag = null;
  mapCategoryFilter.classList.remove("is-dragging");
});

mapCategoryFilter.addEventListener("pointercancel", () => {
  mapCategoryFilterDrag = null;
  mapCategoryFilter.classList.remove("is-dragging");
});

window.addEventListener("resize", clampMapCategoryFilterPosition);

const contentToggleButton = document.querySelector(".all-docks-toggle");
const footerWhatsAppButton = document.querySelector(".site-footer-whatsapp");
let scheduleFooterOverlapUpdate = () => {};

if (contentToggleButton && footerWhatsAppButton) {
  let footerOverlapFrame = 0;
  scheduleFooterOverlapUpdate = () => {
    if (footerOverlapFrame) return;
    footerOverlapFrame = window.requestAnimationFrame(() => {
      footerOverlapFrame = 0;
      contentToggleButton.style.removeProperty("--footer-toggle-clearance");

      const toggleRect = contentToggleButton.getBoundingClientRect();
      const whatsAppRect = footerWhatsAppButton.getBoundingClientRect();
      const overlapsHorizontally =
        toggleRect.left < whatsAppRect.right && toggleRect.right > whatsAppRect.left;
      const overlapsVertically =
        toggleRect.top < whatsAppRect.bottom && toggleRect.bottom > whatsAppRect.top;

      if (overlapsHorizontally && overlapsVertically) {
        const clearance = Math.max(12, window.innerHeight - whatsAppRect.top + 24);
        contentToggleButton.style.setProperty("--footer-toggle-clearance", `${clearance}px`);
      }
    });
  };

  window.addEventListener("scroll", scheduleFooterOverlapUpdate, { passive: true });
  window.addEventListener("resize", scheduleFooterOverlapUpdate);
  document.fonts?.ready.then(scheduleFooterOverlapUpdate);
  scheduleFooterOverlapUpdate();
}

dialog.addEventListener("change", (event) => {
  const mediaSource = event.target.closest('#admin-motion-media-form select[name="source_type"]');
  if (mediaSource) {
    const form = mediaSource.form;
    const isYoutube = mediaSource.value === "youtube";
    const fileField = form.querySelector("[data-motion-file-field]");
    const youtubeField = form.querySelector("[data-motion-youtube-field]");
    const fileInput = form.elements.namedItem("media_file");
    const youtubeInput = form.elements.namedItem("youtube_url");
    const linkField = form.querySelector("[data-motion-link-field]");
    const targetInput = form.elements.namedItem("target_url");
    fileField.hidden = isYoutube;
    fileInput.disabled = isYoutube;
    fileInput.required = !isYoutube;
    youtubeField.hidden = !isYoutube;
    youtubeInput.disabled = !isYoutube;
    youtubeInput.required = isYoutube;
    linkField.hidden = true;
    targetInput.disabled = true;
    targetInput.value = "";
  }

  const motionFile = event.target.closest('#admin-motion-media-form input[name="media_file"]');
  if (motionFile) {
    const form = motionFile.form;
    const file = motionFile.files[0];
    const isGif = Boolean(file && (file.type === "image/gif" || /\.gif$/i.test(file.name)));
    const linkField = form.querySelector("[data-motion-link-field]");
    const targetInput = form.elements.namedItem("target_url");
    linkField.hidden = !isGif;
    targetInput.disabled = !isGif;
    if (!isGif) targetInput.value = "";
  }

  const planForm = event.target.closest("form");
  if (
    planForm
    && (event.target.matches("[data-plan-selector]") || event.target.matches("[data-featured-slot-selector]"))
  ) {
    updatePlanFeaturedQuote(planForm);
  }

  const planFeaturedForm = event.target.closest("#client-plan-featured-publications-form");
  if (planFeaturedForm) updatePlanFeaturedCount(planFeaturedForm);

  const form = event.target.closest("#client-featured-publications-form");
  if (form) updateFeaturedPromotionQuote(form);
});

dialog.addEventListener("submit", (event) => {
  if (event.target.id === "admin-site-popup-form") {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const file = formData.get("popup_image");
    const errorElement = form.querySelector('[role="alert"]');
    const submitButton = form.querySelector('button[type="submit"]');
    if (!(file instanceof File) || !file.size) {
      errorElement.textContent = "Selecciona una imagen para continuar.";
      return;
    }
    if (!["image/jpeg", "image/png", "image/webp", "image/gif"].includes(file.type)) {
      errorElement.textContent = "Selecciona una imagen JPG, PNG, WebP o GIF.";
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      errorElement.textContent = "La imagen no puede superar 10 MB.";
      return;
    }
    submitButton.disabled = true;
    errorElement.textContent = "";
    uploadAdminSitePopup(file, String(formData.get("title") || "").trim())
      .then(async () => {
        await refreshPortalDirectory();
        await renderAdminSection("site-popups");
        showToast("Popup cargado para la portada.");
      })
      .catch((error) => { errorElement.textContent = error.message; })
      .finally(() => { if (submitButton.isConnected) submitButton.disabled = false; });
    return;
  }

  if (event.target.id === "admin-superfeatured-banner-create-form") {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const errorElement = form.querySelector('[role="alert"]');
    const submitButton = form.querySelector('button[type="submit"]');
    submitButton.disabled = true;
    errorElement.textContent = "";
    createAdminSuperfeaturedBanner({
      title: formData.get("title"),
      brief: formData.get("brief"),
      target_url: formData.get("target_url"),
      duration_days: Number(formData.get("duration_days"))
    })
      .then(async () => {
        await renderAdminSection("motion-media");
        showToast("Banner propio creado. Carga el diseño y apruébalo para publicarlo.");
      })
      .catch((error) => { errorElement.textContent = error.message; })
      .finally(() => { if (submitButton.isConnected) submitButton.disabled = false; });
    return;
  }

  const adminBannerUploadForm = event.target.closest(".admin-superfeatured-upload-form");
  const clientBannerUploadForm = event.target.closest(".client-superfeatured-upload-form");
  if (adminBannerUploadForm || clientBannerUploadForm) {
    event.preventDefault();
    const form = adminBannerUploadForm || clientBannerUploadForm;
    const file = new FormData(form).get("banner_image");
    const errorElement = form.querySelector('[role="alert"]');
    const submitButton = form.querySelector('button[type="submit"]');
    if (!(file instanceof File) || !file.size) {
      errorElement.textContent = "Selecciona una imagen para continuar.";
      return;
    }
    if (!["image/jpeg", "image/png", "image/webp", "image/gif"].includes(file.type)) {
      errorElement.textContent = "Selecciona una imagen JPG, PNG, WebP o GIF.";
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      errorElement.textContent = "La imagen no puede superar 10 MB.";
      return;
    }
    submitButton.disabled = true;
    errorElement.textContent = "";
    const upload = adminBannerUploadForm
      ? uploadAdminSuperfeaturedBanner(form.dataset.bannerId, file)
      : uploadPublisherSuperfeaturedBanner(form.dataset.bannerId, file);
    upload
      .then(async () => {
        if (adminBannerUploadForm) {
          await renderAdminSection("motion-media");
          showToast("Diseño cargado. Apruébalo para publicarlo.");
        } else {
          await refreshPublisherAccount();
          showToast("Banner enviado a revisión de Administración.");
        }
      })
      .catch((error) => { errorElement.textContent = error.message; })
      .finally(() => { if (submitButton.isConnected) submitButton.disabled = false; });
    return;
  }

  if (event.target.id === "admin-motion-media-form") {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const sourceType = formData.get("source_type");
    const errorElement = form.querySelector('[role="alert"]');
    const submitButton = form.querySelector('button[type="submit"]');
    const file = formData.get("media_file");
    if (sourceType === "file" && (!file || file.size === 0)) {
      errorElement.textContent = "Selecciona un archivo GIF, MP4 o WebM.";
      return;
    }
    if (sourceType === "file" && file.size > 20 * 1024 * 1024) {
      errorElement.textContent = "El archivo debe pesar como máximo 20 MB.";
      return;
    }
    submitButton.disabled = true;
    errorElement.textContent = "";
    (async () => {
      try {
        if (sourceType === "youtube") {
          await createAdminYoutubeMotionMedia({
            youtube_url: formData.get("youtube_url")
          });
        } else {
          await uploadAdminMotionMedia(file, formData.get("target_url") || "");
        }
        await refreshPortalDirectory();
        await renderAdminSection("motion-media");
        showToast("Contenido agregado a Parral en movimiento.");
      } catch (error) {
        errorElement.textContent = error.message;
      } finally {
        if (submitButton.isConnected) submitButton.disabled = false;
      }
    })();
    return;
  }

  if (event.target.id === "admin-pricing-form" || event.target.id === "admin-site-mode-form") {
    event.preventDefault();
    const form = event.target;
    const isModeForm = form.id === "admin-site-mode-form";
    const errorElement = form.querySelector('[role="alert"]');
    const submitButton = form.querySelector('button[type="submit"]');
    const payload = isModeForm
      ? { site_mode: form.querySelector('input[name="site_mode"]:checked')?.value }
      : {
        prices: Array.from(form.querySelectorAll("input[data-price-type]")).map((input) => ({
          price_type: input.dataset.priceType,
          plan_id: input.dataset.planId || "",
          duration_days: Number(input.dataset.durationDays),
          amount_clp: Number(input.value)
        }))
      };
    submitButton.disabled = true;
    errorElement.textContent = "";
    updateAdminPricing(payload)
      .then(async (saved) => {
        const portal = await loadLocalPortal();
        availablePlans = portal.plans || [];
        siteMode = saved.site_mode || portal.siteMode || "paid";
        featuredPricePerPublication = portal.featuredPricePerPublication || 0;
        superfeaturedBannerDailyPrice = portal.superfeaturedBannerDailyPrice || 0;
        await renderAdminSection("pricing");
        showToast(isModeForm
          ? siteMode === "free"
            ? "Modo gratuito guardado: una publicación por cuenta y sin cobros."
            : "Modo de pago guardado. Los planes y precios se aplican a los registros."
          : "Precios guardados correctamente.");
      })
      .catch((error) => { errorElement.textContent = error.message; })
      .finally(() => { if (submitButton.isConnected) submitButton.disabled = false; });
    return;
  }

  if (event.target.id === "admin-featured-publications-form") {
    event.preventDefault();
    const form = event.target;
    const errorElement = form.querySelector(".admin-featured-picker-error");
    const submitButtons = Array.from(form.querySelectorAll('button[type="submit"]'));
    const publicationIds = Array.from(
      form.querySelectorAll('input[name="publication_ids"]:checked')
    ).map((input) => input.value);
    if (!publicationIds.length) {
      errorElement.textContent = "Selecciona al menos una publicación.";
      return;
    }

    const shouldFeature = event.submitter?.value !== "remove";
    submitButtons.forEach((button) => { button.disabled = true; });
    errorElement.textContent = "";
    let updatedCount = 0;
    (async () => {
      try {
        for (const publicationId of publicationIds) {
          await updateAdminPublicationFeatured(publicationId, shouldFeature);
          updatedCount += 1;
        }
      } catch (error) {
        await renderAdminSection("featured");
        showToast(updatedCount
          ? `Se actualizaron ${updatedCount} de ${publicationIds.length} publicaciones antes del error: ${error.message}`
          : error.message);
        return;
      }

      try {
        await refreshPortalDirectory();
        await renderAdminSection("featured");
        showToast(shouldFeature
          ? "Publicaciones destacadas en el portal."
          : "Se quitaron las publicaciones seleccionadas de los destacados.");
      } catch (error) {
        showToast(`La selección se guardó, pero no se pudo actualizar la vista: ${error.message}`);
      } finally {
        submitButtons.forEach((button) => {
          if (button.isConnected) button.disabled = false;
        });
      }
    })();
    return;
  }

  if (event.target.id === "publisher-registration-form") {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const submitButton = form.querySelector('button[type="submit"]');
    const errorElement = form.querySelector("#registration-error");
    const email = formData.get("email");
    const password = formData.get("password");
    const googleRegistration = form.dataset.googleRegistration === "true";
    const account = {
      full_name: formData.get("full_name"),
      email,
      phone: formData.get("phone"),
      address: formData.get("address"),
      plan_id: formData.get("plan_id"),
      featured_slots: Number(formData.get("featured_slots")),
      superfeatured_banner_days: Number(formData.get("superfeatured_banner_days") || 0),
      superfeatured_banner_title: formData.get("superfeatured_banner_title"),
      superfeatured_banner_brief: formData.get("superfeatured_banner_brief"),
      superfeatured_banner_content_mode: formData.get("superfeatured_banner_content_mode"),
      superfeatured_banner_target_url: formData.get("superfeatured_banner_target_url")
    };
    submitButton.disabled = true;
    errorElement.textContent = "";
    const createAccount = googleRegistration
      ? registerPublisherWithGoogle(account)
      : registerPublisher({ ...account, password });
    let registrationMode = siteMode;
    const finishRegistration = googleRegistration
      ? createAccount.then((result) => {
        registrationMode = result.site_mode || registrationMode;
        return result;
      })
      : createAccount.then((result) => {
        registrationMode = result.site_mode || registrationMode;
        return signInWithPassword(email, password);
      });
    finishRegistration
      .then(() => openAdminPanel())
      .then(() => showToast(registrationMode === "free"
        ? "Cuenta gratuita creada. Puedes administrar una publicación sin cobros."
        : "Cuenta creada. Administración debe registrar el pago para habilitar tus publicaciones."))
      .catch((error) => {
        errorElement.textContent = error.message;
      })
      .finally(() => {
        if (submitButton.isConnected) submitButton.disabled = false;
      });
    return;
  }

  if (event.target.id === "client-plan-renewal-form") {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const errorElement = form.querySelector('[role="alert"]');
    const submitButton = form.querySelector('button[type="submit"]');
    submitButton.disabled = true;
    errorElement.textContent = "";
    requestPublisherPlanRenewal({
      plan_id: formData.get("plan_id"),
      featured_slots: Number(formData.get("featured_slots"))
    })
      .then(async (result) => {
        await refreshPublisherAccount();
        showToast(`Solicitud enviada. Total pendiente: ${new Intl.NumberFormat("es-CL", { style: "currency", currency: "CLP", maximumFractionDigits: 0 }).format(result.total_amount_clp)}.`);
      })
      .catch((error) => { errorElement.textContent = error.message; })
      .finally(() => { if (submitButton.isConnected) submitButton.disabled = false; });
    return;
  }

  if (event.target.id === "client-plan-featured-publications-form") {
    event.preventDefault();
    const form = event.target;
    const errorElement = form.querySelector('[role="alert"]');
    const submitButton = form.querySelector('button[type="submit"]');
    const businessIds = Array.from(form.querySelectorAll('input[name="business_ids"]:checked'))
      .map((input) => input.value);
    if (businessIds.length > Number(form.dataset.maxSlots)) {
      errorElement.textContent = `Tu plan incluye hasta ${form.dataset.maxSlots} publicaciones destacadas.`;
      return;
    }

    submitButton.disabled = true;
    errorElement.textContent = "";
    updatePublisherFeaturedPublications(businessIds)
      .then(async () => {
        await refreshPublisherAccount();
        showToast("Destacados del plan actualizados.");
      })
      .catch((error) => { errorElement.textContent = error.message; })
      .finally(() => { if (submitButton.isConnected) submitButton.disabled = false; });
    return;
  }

  if (event.target.id === "client-featured-publications-form") {
    event.preventDefault();
    const form = event.target;
    const errorElement = form.querySelector('[role="alert"]');
    const submitButton = form.querySelector('button[type="submit"]');
    const businessIds = Array.from(form.querySelectorAll('input[name="business_ids"]:checked'))
      .map((input) => input.value);
    submitButton.disabled = true;
    errorElement.textContent = "";
    requestPublisherFeaturedPublications(businessIds)
      .then(async (result) => {
        await refreshPublisherAccount();
        showToast(`Solicitud de promoción enviada. Total pendiente: ${new Intl.NumberFormat("es-CL", { style: "currency", currency: "CLP", maximumFractionDigits: 0 }).format(result.amount_clp)}.`);
      })
      .catch((error) => { errorElement.textContent = error.message; })
      .finally(() => { if (submitButton.isConnected) submitButton.disabled = false; });
    return;
  }

  if (event.target.id === "client-superfeatured-banner-form") {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const errorElement = form.querySelector('[role="alert"]');
    const submitButton = form.querySelector('button[type="submit"]');
    submitButton.disabled = true;
    errorElement.textContent = "";
    requestPublisherSuperfeaturedBanner({
      title: formData.get("title"),
      brief: formData.get("brief"),
      content_mode: formData.get("content_mode"),
      target_url: formData.get("target_url"),
      duration_days: Number(formData.get("duration_days"))
    })
      .then(async (result) => {
        await refreshPublisherAccount();
        const amount = new Intl.NumberFormat("es-CL", {
          style: "currency",
          currency: "CLP",
          maximumFractionDigits: 0
        }).format(result.amount_clp);
        showToast(`Solicitud enviada. Total pendiente: ${amount}.`);
      })
      .catch((error) => { errorElement.textContent = error.message; })
      .finally(() => { if (submitButton.isConnected) submitButton.disabled = false; });
    return;
  }

  if (event.target.id === "local-login-form") {
    event.preventDefault();
    const formData = new FormData(event.target);
    const submitButton = event.target.querySelector('[data-action="login-submit"]');
    submitButton.disabled = true;
    signInWithPassword(formData.get("email"), formData.get("password"))
      .then(() => openAdminPanel())
      .catch((error) => renderAccountDialog("admin-login", error.message))
      .finally(() => {
        const currentButton = dialogContent.querySelector('[data-action="login-submit"]');
        if (currentButton) currentButton.disabled = false;
      });
    return;
  }

  if (event.target.id === "password-reset-request-form") {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const submitButton = form.querySelector('button[type="submit"]');
    const errorElement = form.querySelector("#password-reset-error");
    const messageElement = form.querySelector("#password-reset-message");
    submitButton.disabled = true;
    errorElement.textContent = "";
    messageElement.textContent = "";
    requestPasswordReset(formData.get("email"))
      .then((response) => {
        messageElement.textContent = response.message;
        form.reset();
      })
      .catch((error) => {
        errorElement.textContent = error.message;
      })
      .finally(() => {
        submitButton.disabled = false;
      });
    return;
  }

  if (event.target.id === "password-reset-confirm-form") {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const submitButton = form.querySelector('button[type="submit"]');
    const errorElement = form.querySelector("#password-reset-error");
    const password = formData.get("password");
    errorElement.textContent = "";
    if (password !== formData.get("password_confirmation")) {
      errorElement.textContent = "Las contraseñas no coinciden.";
      return;
    }
    submitButton.disabled = true;
    completePasswordReset(formData.get("token"), password)
      .then(() => {
        window.history.replaceState(null, "", `${window.location.pathname}${window.location.hash}`);
        renderAccountDialog("admin-login");
        showToast("Contraseña actualizada. Ingresa con tu nueva clave.");
      })
      .catch((error) => {
        errorElement.textContent = error.message;
      })
      .finally(() => {
        if (submitButton.isConnected) submitButton.disabled = false;
      });
    return;
  }

  if (event.target.matches("[data-admin-client-edit]")) {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const submitButton = form.querySelector('button[type="submit"]');
    const errorElement = form.querySelector('[role="alert"]');
    submitButton.disabled = true;
    errorElement.textContent = "";
    updateAdminClient(form.dataset.adminClientEdit, {
      full_name: formData.get("full_name"),
      email: formData.get("email"),
      phone: formData.get("phone"),
      address: formData.get("address"),
      plan_id: formData.get("plan_id"),
      payment_method: formData.get("payment_method")
    })
      .then(() => refreshPortalDirectory())
      .then(() => renderAdminSection("clients"))
      .then(() => showToast("Datos del cliente actualizados."))
      .catch((error) => {
        errorElement.textContent = error.message;
      })
      .finally(() => {
        if (submitButton.isConnected) submitButton.disabled = false;
      });
    return;
  }

  if (event.target.matches("[data-admin-client-payment]")) {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const submitButton = form.querySelector('button[type="submit"]');
    const errorElement = form.querySelector('[role="alert"]');
    submitButton.disabled = true;
    errorElement.textContent = "";
    recordAdminClientPayment(form.dataset.adminClientPayment, {
      paid_at: formData.get("paid_at"),
      payment_method: formData.get("payment_method")
    })
      .then(() => refreshPortalDirectory())
      .then(() => renderAdminSection("clients"))
      .then(() => showToast("Pago registrado; la membresía está vigente desde la fecha indicada."))
      .catch((error) => {
        errorElement.textContent = error.message;
      })
      .finally(() => {
        if (submitButton.isConnected) submitButton.disabled = false;
      });
    return;
  }

  if (event.target.matches("[data-admin-publication-edit]")) {
    event.preventDefault();
    submitPublicationForm(event.target, "admin-edit");
    return;
  }

  if (event.target.id === "client-profile-form") {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const submitButton = form.querySelector('button[type="submit"]');
    const errorElement = form.querySelector('[role="alert"]');
    submitButton.disabled = true;
    errorElement.textContent = "";
    updatePublisherAccount({
      full_name: formData.get("full_name"),
      email: formData.get("email"),
      phone: formData.get("phone"),
      address: formData.get("address")
    })
      .then((updated) => {
        if (currentUser && updated.client) {
          currentUser = {
            ...currentUser,
            full_name: updated.client.full_name,
            email: updated.client.email
          };
          renderTopbarSession();
        }
        return refreshPublisherAccount();
      })
      .then(() => showToast("Información personal actualizada."))
      .catch((error) => {
        errorElement.textContent = error.message;
      })
      .finally(() => {
        if (submitButton.isConnected) submitButton.disabled = false;
      });
    return;
  }

  if (event.target.id === "client-publication-form") {
    event.preventDefault();
    submitPublicationForm(event.target, "client-create");
    return;
  }

  if (event.target.id === "client-publication-edit-form") {
    event.preventDefault();
    submitPublicationForm(event.target, "client-edit");
    return;
  }

  if (event.target.id === "admin-publication-form") {
    event.preventDefault();
    submitPublicationForm(event.target, "admin-create");
    return;
  }

  if (event.target.id === "local-client-form") {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    const submitButton = form.querySelector('button[type="submit"]');
    const errorElement = form.querySelector("#client-form-error");
    submitButton.disabled = true;
    errorElement.textContent = "";
    createAdminClient({
      full_name: formData.get("full_name"),
      email: formData.get("email"),
      phone: formData.get("phone"),
      address: formData.get("address"),
      password: formData.get("password"),
      plan_id: formData.get("plan_id"),
      featured_slots: Number(formData.get("featured_slots")),
      payment_method: formData.get("payment_method")
    })
      .then(() => {
        adminSummary.users += 1;
        dialogContent.querySelector(".admin-overview > div:nth-child(3) strong").textContent = adminSummary.users;
        return renderAdminSection("clients");
      })
      .then(() => showToast("Cliente agregado al directorio comercial."))
      .catch((error) => {
        errorElement.textContent = error.message;
      })
      .finally(() => {
        submitButton.disabled = false;
      });
    return;
  }

  if (event.target.id !== "local-category-form") return;
  event.preventDefault();
  const form = event.target;
  const formData = new FormData(form);
  const submitButton = form.querySelector('button[type="submit"]');
  const errorElement = form.querySelector("#category-form-error");
  submitButton.disabled = true;
  errorElement.textContent = "";
  uploadCategoryImage(formData.get("image"))
    .then((imageUrl) => createCategory({
      name: formData.get("name"),
      eyebrow: formData.get("eyebrow"),
      image_url: imageUrl
    }))
    .then((category) => {
      categories.push(category);
      adminSummary.categories = categories.length;
      renderCategories();
      dialogContent.querySelector(".admin-overview > div:first-child strong").textContent = adminSummary.categories;
      return renderAdminSection("categories");
    })
    .then(() => {
      showToast("Categoría creada y agregada al menú.");
    })
    .catch((error) => {
      errorElement.textContent = error.message;
    })
    .finally(() => {
      submitButton.disabled = false;
    });
});

dialog.addEventListener("input", (event) => {
  const bannerForm = event.target.closest(
    "#publisher-registration-form, #client-superfeatured-banner-form"
  );
  if (bannerForm) updateSuperfeaturedBannerQuote(bannerForm);
  if (event.target.closest("#local-category-form")) updateCategoryPreview();
  if (event.target.matches("#publication-latitude, #publication-longitude")) {
    updatePublicationMarkerFromInputs();
  }
  if (event.target.matches("[data-profile-crop]")) {
    publicationProfileCrop[event.target.dataset.profileCrop] = Number(event.target.value);
    const savedLogo = document.querySelector('input[name="logo_url"]')?.value || "";
    renderPublicationProfilePreview(publicationLogoPreviewUrl || (savedLogo ? safeUrl(savedLogo) : ""));
  }
});

dialog.addEventListener("change", (event) => {
  if (event.target.matches("#publication-profile-image")) {
    const form = event.target.closest("form");
    const file = event.target.files?.[0];
    const errorElement = form?.querySelector(".publication-form-error");
    const cropControls = form?.querySelector("#publication-profile-crop-controls");
    const savedLogo = form?.querySelector('input[name="logo_url"]')?.value || "";
    if (errorElement) errorElement.textContent = "";
    if (file && !["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      if (errorElement) errorElement.textContent = "La foto de perfil debe ser JPG, PNG o WebP.";
      event.target.value = "";
      if (publicationLogoPreviewUrl.startsWith("blob:")) URL.revokeObjectURL(publicationLogoPreviewUrl);
      publicationLogoPreviewUrl = "";
      if (cropControls) cropControls.hidden = true;
      renderPublicationProfilePreview(savedLogo ? safeUrl(savedLogo) : "");
      return;
    }
    if (file && file.size > 10 * 1024 * 1024) {
      if (errorElement) errorElement.textContent = "La foto de perfil no puede superar 10 MB.";
      event.target.value = "";
      if (publicationLogoPreviewUrl.startsWith("blob:")) URL.revokeObjectURL(publicationLogoPreviewUrl);
      publicationLogoPreviewUrl = "";
      if (cropControls) cropControls.hidden = true;
      renderPublicationProfilePreview(savedLogo ? safeUrl(savedLogo) : "");
      return;
    }
    if (publicationLogoPreviewUrl.startsWith("blob:")) URL.revokeObjectURL(publicationLogoPreviewUrl);
    publicationLogoPreviewUrl = file ? URL.createObjectURL(file) : "";
    publicationProfileCrop = { zoom: 1, horizontal: 50, vertical: 50 };
    if (cropControls) cropControls.hidden = !file;
    for (const [name, value] of Object.entries(publicationProfileCrop)) {
      const cropInput = cropControls?.querySelector(`[data-profile-crop="${name}"]`);
      if (cropInput) cropInput.value = String(value);
    }
    renderPublicationProfilePreview(publicationLogoPreviewUrl || (savedLogo ? safeUrl(savedLogo) : ""));
  }
  if (event.target.matches('#local-category-form input[name="image"]')) updateCategoryPreview();
  if (event.target.matches('#admin-publication-form select[name="owner_id"]')) {
    const form = event.target.closest("form");
    const selectedOwner = event.target.selectedOptions[0];
    const isAdminOwner = selectedOwner?.dataset.isAdmin === "true";
    const businessCount = Number(selectedOwner?.dataset.businessCount || 0);
    const businessLimit = Number(selectedOwner?.dataset.businessLimit || 0);
    const atLimit = !isAdminOwner && businessCount >= businessLimit;
    form.querySelector('button[type="submit"]').disabled = !categories.length || atLimit;
    const errorElement = form.querySelector(".publication-form-notice");
    if (errorElement) {
      errorElement.textContent = atLimit
        ? "El cliente alcanzó el límite de publicaciones de su plan."
        : "";
    }
  }
  if (event.target.matches("#publication-cover-image")) {
    const form = event.target.closest("form");
    const errorElement = form?.querySelector(".publication-form-error");
    const file = event.target.files?.[0];
    if (!form || !errorElement) return;
    if (!file) {
      const currentCover = form.querySelector('input[name="cover_image_url"]')?.value || "";
      renderPublicationCoverPreview(currentCover ? safeUrl(currentCover) : "");
      return;
    }
    errorElement.textContent = "Revisando dimensiones de la portada…";
    validatePublicationCoverFile(file)
      .then(({ previewUrl }) => {
        if (!event.target.isConnected || event.target.files?.[0] !== file) {
          URL.revokeObjectURL(previewUrl);
          return;
        }
        if (publicationCoverPreviewUrl.startsWith("blob:")) URL.revokeObjectURL(publicationCoverPreviewUrl);
        publicationCoverPreviewUrl = previewUrl;
        renderPublicationCoverPreview(previewUrl);
        errorElement.textContent = "";
      })
      .catch((error) => {
        if (event.target.isConnected && event.target.files?.[0] === file) {
          event.target.value = "";
          errorElement.textContent = error.message;
        }
      });
    return;
  }
  if (event.target.matches("#publication-images")) {
    const errorElement = event.target.closest("form")?.querySelector(".publication-form-error");
    if (!errorElement) return;
    const files = Array.from(event.target.files || []);
    if (publicationPhotos.length + files.length > 10) {
      errorElement.textContent = "La galería admite un máximo de 10 fotos.";
      event.target.value = "";
      return;
    }
    const unsupported = files.find((file) => !["image/jpeg", "image/png", "image/webp"].includes(file.type));
    if (unsupported) {
      errorElement.textContent = "Las fotos deben estar en formato JPG, PNG o WebP.";
      event.target.value = "";
      return;
    }
    const oversized = files.find((file) => file.size > 10 * 1024 * 1024);
    if (oversized) {
      errorElement.textContent = "Cada foto debe pesar hasta 10 MB.";
      event.target.value = "";
      return;
    }
    errorElement.textContent = "";
    publicationPhotos.push(...files.map((file) => ({
      file,
      imageUrl: "",
      previewUrl: URL.createObjectURL(file)
    })));
    event.target.value = "";
    renderPublicationPhotoPreview();
  }
});

dialog.addEventListener("click", (event) => {
  const photoButton = event.target.closest("[data-photo]");
  if (photoButton && dialog.dataset.dialogView === "shop") {
    state.photoIndex = Number(photoButton.dataset.photo);
    renderLightbox();
    return;
  }
  if (event.target === dialog) {
    if (dialog.dataset.dialogView.startsWith("shop")) closeShopDialogWithFade();
    else dialog.close();
  }
});

dialog.addEventListener("cancel", (event) => {
  if (dialog.dataset.dialogView === "shop-lightbox") {
    event.preventDefault();
    renderShopDetailDialog();
  } else if (dialog.dataset.dialogView === "shop") {
    event.preventDefault();
    closeShopDialogWithFade();
  }
});

dialog.addEventListener("close", () => {
  disposeShopLocationMap();
  dialog.querySelector("#dialog-mascot")?.remove();
  dialog.classList.remove("is-closing");
  state.lightboxPointerStartX = null;
  if (!dialog.dataset.dialogView.startsWith("shop")) {
    scheduleMascotIdle(2000);
    return;
  }
  dialog.dataset.dialogView = "account";
  dialog.classList.remove("shop-dialog");
  dialog.classList.remove("is-lightbox");
  state.shopId = null;
  const pageMascot = document.querySelector("#portal-mascot");
  const mascotRestoreButton = document.querySelector("#mascot-restore");
  if (pageMascot) pageMascot.hidden = mascotDismissed;
  if (mascotRestoreButton) mascotRestoreButton.hidden = !mascotDismissed;
  if (!mascotDismissed) {
    setMascotLocation(state.categoryId ? "panel" : "categories");
    setMascotPose(state.categoryId ? "look" : "stand");
    playMascotSequence(["blink"]);
  }
  renderCategories();
  renderPanel();
});

storyViewerDialog.addEventListener("click", (event) => {
  if (event.target === storyViewerDialog) storyViewerDialog.close();
});

storyViewerDialog.addEventListener("input", (event) => {
  if (event.target.matches("[data-story-text]") && storyViewer) {
    storyViewer.draftText = event.target.value;
  }
});

storyViewerDialog.addEventListener("change", (event) => {
  if (!event.target.matches("[data-story-image]") || !storyViewer) return;
  const file = event.target.files?.[0];
  if (!file) return;
  if (!["image/jpeg", "image/png", "image/webp", "image/gif"].includes(file.type)) {
    storyViewerContent.querySelector("[data-story-error]").textContent = "Selecciona una imagen JPG, PNG, WebP o GIF.";
    event.target.value = "";
    return;
  }
  if (file.size > 10 * 1024 * 1024) {
    storyViewerContent.querySelector("[data-story-error]").textContent = "La imagen no puede superar 10 MB.";
    event.target.value = "";
    return;
  }
  if (storyViewer.imagePreviewUrl) URL.revokeObjectURL(storyViewer.imagePreviewUrl);
  storyViewer.imageFile = file;
  storyViewer.imagePreviewUrl = URL.createObjectURL(file);
  renderStoryComposer();
});

storyViewerDialog.addEventListener("close", () => {
  window.clearTimeout(storyViewerTimer);
  if (storyViewer?.imagePreviewUrl) URL.revokeObjectURL(storyViewer.imagePreviewUrl);
  storyViewer = null;
});

document.addEventListener("keydown", (event) => {
  if (storyViewerDialog.open && (event.key === "ArrowLeft" || event.key === "ArrowRight")) {
    moveStoryViewer(event.key === "ArrowRight" ? 1 : -1);
    return;
  }
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    searchInput.focus();
  }
  if (!dialog.open || (event.key !== "ArrowLeft" && event.key !== "ArrowRight")) return;
  if (!dialogContent.querySelector(".lightbox-image")) return;
  const shop = getSelectedShop();
  if (!shop) return;
  moveLightboxPhoto(event.key === "ArrowRight" ? 1 : -1);
});

renderCategories();
requestAnimationFrame(animateCategoryCarousel);
renderFeaturedCarousel();
renderMotionMedia();
renderTopbarSession();
void initializeTopbarSession();
initializeMascot();
void loadNews();
startPortalFeatureHints();
window.setInterval(advanceNewsCarousel, 5000);
window.setInterval(advanceFeaturedCarousel, 4300);
window.setInterval(() => {
  if (!document.hidden) advanceMotionMediaLayer();
}, 8_000);
window.addEventListener("resize", layoutMotionMediaLayers, { passive: true });
window.setInterval(() => {
  if (!document.hidden) void loadNews();
}, 60 * 60 * 1000);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) void loadNews();
});
const initialQuery = new URLSearchParams(window.location.search);
const initialFragment = new URLSearchParams(window.location.hash.slice(1));
const passwordResetToken = initialFragment.get("reset_token") || initialQuery.get("reset_token");
if (passwordResetToken) {
  window.history.replaceState(null, "", window.location.pathname);
  renderAccountDialog("password-reset-confirm", passwordResetToken);
} else if (initialQuery.has("google_registration")) {
  window.history.replaceState(null, "", `${window.location.pathname}${window.location.hash}`);
  getGoogleRegistration()
    .then((registration) => {
      const draft = registration.registration_draft || {};
      renderAccountDialog("register", draft.plan_id || "", registration, draft);
    })
    .catch((error) => {
      renderAccountDialog("register", "", null, {}, error.message);
    });
} else if (initialQuery.has("google_login")) {
  const existingAccount = initialQuery.get("google_login") === "existing";
  window.history.replaceState(null, "", `${window.location.pathname}${window.location.hash}`);
  openAdminPanel()
    .then(() => showToast(existingAccount
      ? "Ya existía una cuenta con ese correo. Iniciaste sesión con Google."
      : "Ingresaste con Google."));
} else if (initialQuery.has("google_error")) {
  const errorMessages = {
    account_linked: "Esta cuenta ya está vinculada a otra cuenta de Google.",
    account_unavailable: "Esta cuenta comercial no está disponible.",
    cancelled: "No se completó la autenticación con Google.",
    invalid_state: "La solicitud de Google expiró o no es válida. Intenta nuevamente.",
    not_registered: "No encontramos una cuenta vinculada a Google. Regístrate o inicia sesión con tu correo.",
    oauth_failed: "No se pudo completar la autenticación con Google.",
    verification_failed: "No pudimos verificar tu identidad de Google."
  };
  const message = errorMessages[initialQuery.get("google_error")]
    || "No se pudo completar la autenticación con Google.";
  const mode = initialQuery.get("google_mode");
  window.history.replaceState(null, "", `${window.location.pathname}${window.location.hash}`);
  if (mode === "register") renderAccountDialog("register", "", null, {}, message);
  else renderAccountDialog("admin-login", message);
}

if (
  !passwordResetToken
  && !initialQuery.has("google_registration")
  && !initialQuery.has("google_login")
  && !initialQuery.has("google_error")
) {
  window.setTimeout(showInitialSitePopup, 0);
}
