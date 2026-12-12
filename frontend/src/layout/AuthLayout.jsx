/* eslint-disable react/prop-types */

import { useTheme } from "../context/ThemeContext";
import Icon from "../components/custom/icon/Icon";
import { Button } from "@/components/ui/button";
import ErrorBoundary from "../components/custom/ErrorBoundary";
import {
  APP_NAME,
  APP_TAGLINE,
  APP_DESCRIPTION,
  COMPANY_NAME,
  APP_LOGO_URL,
} from "@/config/appConfig";

function AuthLayout({ children }) {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="relative h-screen min-h-screen flex bg-background overflow-hidden">
      {/* Theme Toggle */}
      <Button
        onClick={toggleTheme}
        size="icon"
        variant="outline"
        className="fixed top-6 right-6 z-50 flex h-12 w-12 items-center justify-center rounded border border-border shadow-md transition hover:scale-110 hover:rotate-12"
        aria-label="Toggle theme"
      >
        <Icon name={theme === "light" ? "moon" : "sun"} size="20px" />
      </Button>

      {/* LEFT : Branding Section */}
      <div className="relative hidden lg:flex w-1/2 h-full flex-col justify-between bg-linear-to-br from-primary via-primary/75 to-secondary p-10 xl:p-14 overflow-hidden text-white shrink-0">
        {/* 1. TOP HEADER : Logo & Brand Title */}
        <div className="relative z-10 flex items-center gap-3.5 animate-in fade-in slide-in-from-top duration-700">
          <div className="flex h-12 w-12 items-center justify-center rounded bg-white/10 backdrop-blur-md border border-white/20 shadow-inner p-1.5 shrink-0">
            <img
              src={APP_LOGO_URL}
              alt={`${APP_NAME} Logo`}
              className="h-full w-full object-contain"
              loading="lazy"
              decoding="async"
            />
          </div>
          <div>
            <span className="block text-2xl font-black tracking-wider uppercase leading-none font-syne text-white">
              {APP_NAME}
            </span>
            <span className="block text-sm font-medium tracking-widest uppercase text-white/70 mt-1">
              {APP_TAGLINE}
            </span>
          </div>
        </div>

        {/* 2. MIDDLE : Main Content Stack */}
        <div className="relative z-10 my-auto max-w-lg space-y-6 animate-in fade-in slide-in-from-left duration-700 py-8">
          {/* Hero Headline */}
          <h1 className="text-4xl xl:text-5xl font-extrabold tracking-tight leading-tight text-white">
            Automate your <br />
            <span className="bg-linear-to-r from-teal-100 via-cyan-100 to-white bg-clip-text text-transparent">
              Compliance & Security
            </span>
          </h1>

          {/* Subheading / Description */}
          <p className="text-base text-white/85 leading-relaxed">
            {APP_DESCRIPTION} — streamlining audits, gap analysis, and real-time
            evidence collection in one unified platform.
          </p>

          {/* Feature List (Sleek rows with frosted icon boxes) */}
          <div className="space-y-3.5 pt-2">
            {[
              {
                icon: "verified",
                text: "Automated AI-powered gap analysis & audit",
              },
              {
                icon: "security",
                text: "Multi-framework support (ISO 27001, NIST, SOC 2)",
              },
              {
                icon: "analytics",
                text: "Real-time compliance monitoring & insights",
              },
              {
                icon: "shield-check",
                text: "Comprehensive audit logs & evidence reports",
              },
            ].map((f, i) => (
              <div
                key={f.text}
                className="flex items-center gap-3.5 text-white/90 transition hover:translate-x-1"
                style={{ animationDelay: `${i * 100}ms` }}
              >
                <div className="flex h-9 w-9 items-center justify-center rounded bg-white/10 backdrop-blur-md border border-white/15 text-white shadow-xs shrink-0">
                  <Icon name={f.icon} size="18px" />
                </div>
                <span className="text-sm font-medium tracking-wide">
                  {f.text}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* 3. BOTTOM : Trust Pill & Company Info */}
        <div className="relative z-10 animate-in fade-in slide-in-from-bottom duration-700">
          <div className="inline-flex items-center gap-2.5 rounded bg-white/10 backdrop-blur-md border border-white/15 px-4 py-2 text-xs font-medium text-white/90">
            <Icon
              name="shield-check"
              size="16px"
              className="text-emerald-400 shrink-0"
            />
            <span>Powered by {COMPANY_NAME}</span>
          </div>
        </div>
      </div>

      {/* RIGHT : Form Section */}
      <div className="flex w-full lg:w-1/2 h-full items-center justify-center p-6 sm:p-8 bg-background overflow-y-auto">
        <div
          className="
            w-full max-w-md my-auto
            animate-in fade-in slide-in-from-right
            duration-700
          "
        >
          <ErrorBoundary variant="page" showHomeButton={false}>
            {children}
          </ErrorBoundary>
          <p className="mt-4 text-xs text-muted-foreground/50 text-center">
            © {new Date().getFullYear()} {COMPANY_NAME}. All rights reserved.
          </p>
        </div>
      </div>
    </div>
  );
}

export default AuthLayout;
