/* eslint-disable react/prop-types */

import { AuthContext } from "@/context/authContext/AuthContext";
import { useContext } from "react";
import { Navigate } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";

const ProtectedRoute = ({ children }) => {
  const { isAuthenticated, user } = useContext(AuthContext);

  if (!isAuthenticated) {
    return <Navigate to={ROUTES.auth.login} replace />;
  }

  if (user?.needsPasswordChange) {
    return <Navigate to={ROUTES.auth.changePassword} replace />;
  }

  return children;
};

export default ProtectedRoute;
