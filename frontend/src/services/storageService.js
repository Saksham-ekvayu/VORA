/**
 * Configurable Storage Service
 *
 * Chooses between sessionStorage and localStorage based on the environment variable:
 * VITE_AUTH_STORAGE_TYPE="session" | "local" (defaults to "session")
 */

const STORAGE_TYPE = (
  import.meta.env?.VITE_AUTH_STORAGE_TYPE || "session"
).toLowerCase();

function getStorageInstance() {
  if (typeof window === "undefined") {
    return {
      getItem: () => null,
      setItem: () => {},
      removeItem: () => {},
      clear: () => {},
    };
  }

  return STORAGE_TYPE === "local" ? window.localStorage : window.sessionStorage;
}

const activeStorage = getStorageInstance();

export const authStorage = {
  get: (key) => {
    try {
      return activeStorage.getItem(key);
    } catch (err) {
      console.error(`authStorage.get error for key "${key}":`, err);
      return null;
    }
  },

  set: (key, value) => {
    try {
      activeStorage.setItem(key, value);
    } catch (err) {
      console.error(`authStorage.set error for key "${key}":`, err);
    }
  },

  remove: (key) => {
    try {
      activeStorage.removeItem(key);
    } catch (err) {
      console.error(`authStorage.remove error for key "${key}":`, err);
    }
  },

  clear: () => {
    try {
      activeStorage.clear();
    } catch (err) {
      console.error("authStorage.clear error:", err);
    }
  },

  getJson: (key) => {
    try {
      const item = activeStorage.getItem(key);
      return item ? JSON.parse(item) : null;
    } catch {
      return null;
    }
  },

  setJson: (key, value) => {
    try {
      activeStorage.setItem(key, JSON.stringify(value));
    } catch (err) {
      console.error(`authStorage.setJson error for key "${key}":`, err);
    }
  },

  storageType: STORAGE_TYPE,
};
