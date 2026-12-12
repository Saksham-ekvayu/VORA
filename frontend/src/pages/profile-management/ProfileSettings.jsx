import { lazy, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "@/context/authContext/useAuth";
import { queryKeys } from "@/lib/queryKeys";
import { getMfaStatusApi } from "@/services/authService";
import PageTitle from "@/components/custom/PageTitle";
import Icon from "@/components/custom/icon/Icon";
import CardWrapper from "@/components/custom/CardWrapper";
import CustomBadge from "@/components/custom/CustomBadge";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { Button } from "@/components/ui/button";
import { ROUTES } from "@/routes/constants/route.constant";
import { COLOR_EMERALD, COLOR_RED } from "@/utils/commonUtils";

const ChangePasswordModal = lazy(
  () => import("./components/ChangePasswordModal")
);
const LogoutConfirmModal = lazy(
  () => import("@/components/custom/modal/LogoutConfirmModal")
);

function ProfileSettings() {
  const [isPasswordModalOpen, setIsPasswordModalOpen] = useState(false);
  const [isLogoutConfirmOpen, setIsLogoutConfirmOpen] = useState(false);
  const { logout } = useAuth();
  const navigate = useNavigate();

  const { data: mfaEnabled = false } = useQuery({
    queryKey: queryKeys.auth.mfaStatus(),
    queryFn: async () => {
      try {
        const res = await getMfaStatusApi();
        return Boolean(res?.data?.enabled);
      } catch {
        return false;
      }
    },
  });

  return (
    <div className="my-2 w-full space-y-4">
      <PageTitle title="Settings" />

      <CardWrapper
        left={
          <div>
            <h2 className="text-xl font-bold tracking-tight text-foreground">
              Account Settings
            </h2>
            <p className="text-sm font-normal text-muted-foreground">
              Manage your account preferences and security options.
            </p>
          </div>
        }
      >
        <div className="divide-y divide-border">
          <div className="flex flex-col gap-3 py-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded bg-primary/10 text-primary">
                <Icon name="lock" size="28px" />
              </div>
              <div>
                <h3 className="font-semibold text-foreground">
                  Change Password
                </h3>
                <p className="mt-1 text-sm text-muted-foreground">
                  Update your account password regularly to keep it secure.
                </p>
              </div>
            </div>
            <Button
              type="button"
              variant="outline"
              className="shrink-0 border-primary/50 text-primary hover:border-primary hover:bg-primary/5"
              onClick={() => setIsPasswordModalOpen(true)}
            >
              Change Password
            </Button>
          </div>

          <div className="flex flex-col gap-3 py-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded bg-primary/10 text-primary">
                <Icon name="security" size="30px" />
              </div>
              <div>
                <h3 className="font-semibold text-foreground">
                  Multi-Factor Authentication (MFA)
                </h3>
                <p className="mt-1 text-sm text-muted-foreground">
                  Add an extra layer of security with an authenticator app, such
                  as Google Authenticator or Microsoft Authenticator.
                </p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {mfaEnabled
                    ? "Authenticator app (TOTP) is active on your account."
                    : "Protect your account by enabling an authenticator app."}
                </p>
              </div>
            </div>
            <div className="flex shrink-0 items-center gap-2 sm:flex-col sm:items-end">
              <CustomBadge
                label={mfaEnabled ? "Enabled" : "Not Enabled"}
                color={mfaEnabled ? COLOR_EMERALD : COLOR_RED}
                size="sm"
              />
              <Button
                type="button"
                variant="outline"
                className="border-primary/50 text-primary hover:border-primary hover:bg-primary/5"
                onClick={() => navigate(ROUTES.profile.mfa)}
              >
                Manage MFA
              </Button>
            </div>
          </div>

          <div className="flex flex-col gap-3 py-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded bg-destructive/10 text-destructive">
                <Icon name="power" size="26px" />
              </div>
              <div>
                <h3 className="font-semibold text-foreground">Logout</h3>
                <p className="mt-1 text-sm text-muted-foreground">
                  Sign out of your active VORA session on this device.
                </p>
              </div>
            </div>
            <Button
              type="button"
              variant="destructive"
              className="shrink-0 gap-2"
              onClick={() => setIsLogoutConfirmOpen(true)}
            >
              <Icon name="power" size="16px" />
              Logout
            </Button>
          </div>
        </div>
      </CardWrapper>

      {isPasswordModalOpen && (
        <LazyBoundary fallback={null}>
          <ChangePasswordModal
            isOpen={isPasswordModalOpen}
            onClose={() => setIsPasswordModalOpen(false)}
          />
        </LazyBoundary>
      )}

      {isLogoutConfirmOpen && (
        <LazyBoundary fallback={null}>
          <LogoutConfirmModal
            open={isLogoutConfirmOpen}
            onCancel={() => setIsLogoutConfirmOpen(false)}
            onConfirm={() => logout()}
          />
        </LazyBoundary>
      )}
    </div>
  );
}

export default ProfileSettings;
