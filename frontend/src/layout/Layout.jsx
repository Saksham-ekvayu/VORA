/* eslint-disable react/prop-types */

import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { generateBreadcrumbs, PAGE_TITLES } from "../utils/generateBreadcrumbs";
import { useAuth } from "../context/authContext/useAuth";
import Header from "./Header";
import Sidebar from "./Sidebar";
import Footer from "./Footer";
import ErrorBoundary from "../components/custom/ErrorBoundary";

function Layout({ children }) {
  const location = useLocation();
  const { user } = useAuth();
  // Using a local state to force a re-render when global labels change
  const [tick, setTick] = useState(0);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

  useEffect(() => {
    const handleTitleUpdate = () => setTick((t) => t + 1);
    globalThis.addEventListener("vora:title-update", handleTitleUpdate);
    return () =>
      globalThis.removeEventListener("vora:title-update", handleTitleUpdate);
  }, []);

  const breadcrumbs = generateBreadcrumbs(location.pathname, user?.role);

  // Use custom page title if mapped, else dynamic label, else breadcrumb label
  const lastSegment =
    location.pathname.split("/").findLast(Boolean) || "dashboard";

  const pageTitle =
    globalThis.__VORA_BREADCRUMB_LABELS__?.[lastSegment] ||
    PAGE_TITLES[lastSegment] ||
    breadcrumbs[breadcrumbs.length - 1]?.label ||
    "";

  return (
    <div className="h-screen h-dvh flex w-full overflow-hidden">
      <Sidebar isCollapsed={isSidebarCollapsed} />
      <div
        className={`${
          isSidebarCollapsed ? "w-full" : "w-[82%]"
        } flex-1 min-w-0 flex flex-col overflow-y-auto transition-all duration-300`}
      >
        <div className="w-full px-3 sm:px-2 flex-1">
          <Header
            pageTitle={pageTitle}
            breadcrumbs={breadcrumbs}
            tick={tick}
            isSidebarCollapsed={isSidebarCollapsed}
            onToggleSidebar={() => setIsSidebarCollapsed((prev) => !prev)}
          />
          <div>
            <ErrorBoundary resetKeys={[location.pathname]} variant="page">
              {children}
            </ErrorBoundary>
          </div>
        </div>
        <Footer />
      </div>
    </div>
  );
}

export default Layout;
