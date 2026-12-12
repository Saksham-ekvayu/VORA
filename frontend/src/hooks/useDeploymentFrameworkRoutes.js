import { useAuth } from "@/context/authContext/useAuth";
import {
  ROUTES,
  getDeploymentFrameworkRoutesByRole,
} from "@/routes/constants/route.constant";
import { isOrgExpert } from "@/utils/commonUtils";

/**
 * Role-aware hook for deployment framework navigation routes.
 * Resolves to `/requested-deployment-frameworks/...` ONLY for org-expert,
 * and `/deployment-frameworks/...` for all other org roles.
 */
export default function useDeploymentFrameworkRoutes() {
  const { user } = useAuth();
  const role = user?.role;
  const isOrgExpertRole = isOrgExpert(role);
  const routes = getDeploymentFrameworkRoutesByRole(role);

  return {
    role,
    isOrgExpertRole,
    list: routes.list,
    details: (id) => routes.details(id),
    packageAnalysis: (id, query = {}) => routes.packageAnalysis(id, query),
    analysis: (id, query = {}) => routes.packageAnalysis(id, query),
    byRole: ROUTES.deploymentFrameworks.byRole,
  };
}
