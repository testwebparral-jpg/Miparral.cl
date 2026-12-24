import { getGoogleMapsApiKey } from "./localApi.js";

let mapsApiPromise;

export function loadGoogleMapsApi() {
  if (window.google?.maps) return Promise.resolve(window.google.maps);
  const apiKey = getGoogleMapsApiKey();
  if (!apiKey) {
    return Promise.reject(new Error("Configura GOOGLE_MAPS_API_KEY en el servidor local para habilitar el selector del mapa."));
  }
  if (mapsApiPromise) return mapsApiPromise;

  mapsApiPromise = new Promise((resolve, reject) => {
    const callbackName = "__ciudadMapsReady";
    const script = document.createElement("script");
    window[callbackName] = () => {
      delete window[callbackName];
      resolve(window.google.maps);
    };
    script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(apiKey)}&callback=${callbackName}&v=weekly`;
    script.async = true;
    script.onerror = () => {
      delete window[callbackName];
      reject(new Error("No se pudo cargar Google Maps. Revisa la clave y sus restricciones."));
    };
    document.head.appendChild(script);
  });

  return mapsApiPromise;
}
