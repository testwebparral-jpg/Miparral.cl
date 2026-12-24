const LEAFLET_CSS_URL = "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.css";
const LEAFLET_JS_URL = "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.js";
const LEAFLET_CSS_INTEGRITY = "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=";
const LEAFLET_JS_INTEGRITY = "sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=";

let leafletPromise;

export function loadLeaflet() {
  if (window.L?.map) return Promise.resolve(window.L);
  if (leafletPromise) return leafletPromise;

  leafletPromise = Promise.all([
    new Promise((resolve, reject) => {
      const stylesheet = document.createElement("link");
      stylesheet.rel = "stylesheet";
      stylesheet.href = LEAFLET_CSS_URL;
      stylesheet.integrity = LEAFLET_CSS_INTEGRITY;
      stylesheet.crossOrigin = "anonymous";
      stylesheet.onload = resolve;
      stylesheet.onerror = () => reject(new Error("No se pudieron cargar los estilos del mapa."));
      document.head.appendChild(stylesheet);
    }),
    new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = LEAFLET_JS_URL;
      script.integrity = LEAFLET_JS_INTEGRITY;
      script.crossOrigin = "anonymous";
      script.onload = () => {
        if (window.L?.map) resolve(window.L);
        else reject(new Error("La biblioteca del mapa no está disponible."));
      };
      script.onerror = () => reject(new Error("No se pudo cargar el mapa. Revisa tu conexión a internet."));
      document.head.appendChild(script);
    })
  ])
    .then(([, leaflet]) => leaflet)
    .catch((error) => {
      leafletPromise = null;
      throw error;
    });

  return leafletPromise;
}
