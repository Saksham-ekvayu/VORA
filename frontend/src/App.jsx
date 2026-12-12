import { BrowserRouter as Router } from "react-router-dom";
import { HelmetProvider } from "react-helmet-async";
import { QueryClientProvider } from "@tanstack/react-query";
import AppRoutes from "./routes/routes";
import { AuthProvider } from "./context/authContext/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { ProfileProvider } from "./context/profileContext/ProfileContext";
import { NotificationProvider } from "./context/notificationContext/NotificationContext";
import AppToaster from "./components/custom/AppToaster";
import ErrorBoundary from "./components/custom/ErrorBoundary";
import { queryClient } from "./lib/queryClient";

function AppContent() {
  return (
    <>
      <AppRoutes />
      <AppToaster />
    </>
  );
}

function App() {
  return (
    <ErrorBoundary variant="full">
      <QueryClientProvider client={queryClient}>
        <HelmetProvider>
          <Router>
            <AuthProvider>
              <ThemeProvider>
                <ProfileProvider>
                  <NotificationProvider>
                    <AppContent />
                  </NotificationProvider>
                </ProfileProvider>
              </ThemeProvider>
            </AuthProvider>
          </Router>
        </HelmetProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}

export default App;
