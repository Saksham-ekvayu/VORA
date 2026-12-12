import {
  APP_NAME,
  COMPANY_LOGO_URL,
  COMPANY_NAME,
  COMPANY_WEBSITE,
} from "@/config/appConfig";

function Footer() {
  return (
    <footer className="w-full h-14 shrink-0 mt-4 border-t border-border bg-card/20 backdrop-blur-xs text-xs text-muted-foreground/60 transition-colors flex items-center">
      <div className="flex flex-col sm:flex-row items-center justify-between gap-2 w-full px-4">
        <p className="font-medium">
          © {new Date().getFullYear()} {APP_NAME}. All rights reserved.
        </p>
        <div className="flex items-center gap-1.5 font-medium">
          <span>Powered by</span>
          <a
            href={COMPANY_WEBSITE}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-1.5 font-extrabold text-primary/70 hover:text-primary transition-all tracking-wide"
          >
            <img
              src={COMPANY_LOGO_URL}
              alt="Ekvayu Logo"
              className="h-8 w-8 object-contain inline-block"
              loading="lazy"
              decoding="async"
            />
            <span>{COMPANY_NAME}</span>
          </a>
        </div>
      </div>
    </footer>
  );
}

export default Footer;
