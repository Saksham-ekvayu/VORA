/**
 * appConfig.js
 * ─────────────────────────────────────────────
 * Central configuration for VORA application and
 * author / company branding information.
 *
 * Update values here — they will propagate to the
 * entire frontend automatically.
 */

// ── Application ────────────────────────────────
export const APP_NAME = import.meta.env.VITE_APP_NAME || "VORA";
export const APP_TAGLINE = "AI Compliance Platform";
export const APP_DESCRIPTION =
  "AI-powered compliance and framework management platform";
export const APP_VERSION = "1.0.0";

// ── Logo / Favicon ──────────────────────────────
export const APP_LOGO_URL = "/vora_transparent.png";
export const APP_FAVICON_URL = "/vora_transparent.png";

// ── Author / Company ────────────────────────────
export const COMPANY_NAME = "Ekvayu Tech Pvt. Ltd.";
export const COMPANY_FULL_NAME = "Ekvayu Tech Private Limited";
export const COMPANY_WEBSITE = "https://www.ekvayu.com";
export const COMPANY_LOGO_URL = "/ekvayu_logo.png"; // relative to /public
export const COMPANY_EMAIL = "contactwithus@ekvayu.com"; // relative to /public

// ── SEO / Meta ──────────────────────────────────
export const APP_TITLE =
  import.meta.env.VITE_APP_TITLE || `${APP_NAME} – ${APP_TAGLINE}`;
