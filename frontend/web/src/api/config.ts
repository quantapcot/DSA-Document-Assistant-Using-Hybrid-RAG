export const USE_MOCK_API = import.meta.env.VITE_USE_MOCK_API === "true";

const defaultBase = import.meta.env.PROD ? "" : "http://127.0.0.1:8000";
export const API_BASE_URL = USE_MOCK_API
  ? ""
  : (import.meta.env.VITE_API_BASE_URL || defaultBase).replace(/\/+$/, "");
