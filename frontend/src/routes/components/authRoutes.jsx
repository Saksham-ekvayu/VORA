/* eslint-disable react-refresh/only-export-components */
import { createAuthRoutes } from "../utils/routeFactory";
import { ForgotPassword, Login, ResetPassword } from "../utils/routeImports";
import { ROUTE_PATHS } from "../constants/route.constant";

const authRoutes = createAuthRoutes([
  { key: "login", path: ROUTE_PATHS.AUTH_LOGIN, component: Login },
  {
    key: "forgot-password",
    path: ROUTE_PATHS.AUTH_FORGOT_PASSWORD,
    component: ForgotPassword,
  },
  {
    key: "reset-password",
    path: ROUTE_PATHS.AUTH_RESET_PASSWORD,
    component: ResetPassword,
  },
]);

export default authRoutes;
