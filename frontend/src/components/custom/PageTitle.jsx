/* eslint-disable react/prop-types */

import { APP_NAME, APP_TAGLINE } from "@/config/appConfig";
import { Helmet } from "react-helmet-async";

/**
 * PageTitle
 * Renders a <title> tag via react-helmet-async.
 * Automatically appends " | {APP_NAME}" so every page
 * only needs to pass its own page-level title.
 *
 * Usage:
 *   <PageTitle title="Profiles" />
 *   → <title>Profiles | VORA</title>
 *
 * @param {string} title - The page-specific title
 */
export default function PageTitle({ title }) {
  return (
    <Helmet>
      <title>
        {title ? `${title} | ${APP_NAME} - ${APP_TAGLINE}` : APP_NAME}
      </title>
    </Helmet>
  );
}
