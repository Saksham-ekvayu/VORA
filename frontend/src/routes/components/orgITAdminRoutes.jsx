/* eslint-disable react-refresh/only-export-components */
import { createProtectedRoutes } from "../utils/routeFactory";
import {
  EvidenceCollectorMonitoring,
  EvidenceCollectorSetup,
  EvidenceDetails,
  Evidences,
} from "../utils/routeImports";
import { ROUTE_PATHS } from "../constants/route.constant";

const orgITAdminRoutes = createProtectedRoutes([
  {
    key: "evidence-collector-monitoring",
    path: ROUTE_PATHS.EVIDENCE_COLLECTOR_MONITORING,
    component: EvidenceCollectorMonitoring,
  },
  {
    key: "evidence-collector-setup",
    path: ROUTE_PATHS.EVIDENCE_COLLECTOR_SETUP,
    component: EvidenceCollectorSetup,
  },
  {
    key: "evidences",
    path: ROUTE_PATHS.EVIDENCES,
    component: Evidences,
  },
  {
    key: "evidence-details",
    path: ROUTE_PATHS.EVIDENCE_DETAILS,
    component: EvidenceDetails,
  },
]);

export default orgITAdminRoutes;
