/* eslint-disable react/prop-types */

import { useState } from "react";
import { toast } from "sonner";
import { disableMfaApi, formatMfaErrorMessage } from "@/services/authService";
import Icon from "@/components/custom/icon/Icon";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import OtpInput from "@/components/custom/OtpInput";

function MfaDisableModal({ isOpen, onClose, onSuccess }) {
  const [useRecoveryCode, setUseRecoveryCode] = useState(false);
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [recoveryCode, setRecoveryCode] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const resetState = () => {
    setUseRecoveryCode(false);
    setPassword("");
    setCode("");
    setRecoveryCode("");
  };

  const handleOpenChange = (open) => {
    if (!open && !isSubmitting) {
      resetState();
      onClose();
    }
  };

  const handleConfirm = async (e) => {
    e.preventDefault();
    if (isSubmitting) return;
    if (!password) {
      toast.error("Please enter your current password");
      return;
    }
    if (useRecoveryCode && !recoveryCode.trim()) {
      toast.error("Please enter a recovery code");
      return;
    }
    if (!useRecoveryCode && code.length !== 6) {
      toast.error("Please enter the 6-digit authenticator code");
      return;
    }

    try {
      setIsSubmitting(true);
      const res = await disableMfaApi({
        password,
        ...(useRecoveryCode ? { recoveryCode: recoveryCode.trim() } : { code }),
      });
      toast.success(res?.message || "Two-factor authentication disabled");
      resetState();
      await onSuccess?.();
      onClose();
    } catch (err) {
      toast.error(formatMfaErrorMessage(err, "Failed to disable MFA"));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto rounded sm:max-w-md">
        <ModalHeader
          icon="shield"
          title="Disable Multi-Factor Authentication"
          description="Enter your current password and confirm with a verification code."
        />

        <form onSubmit={handleConfirm}>
          <div className="p-2 space-y-4">
            <div className="flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50/70 p-3 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/30 dark:text-red-300">
              <Icon name="warning" size="16px" className="mt-0.5 shrink-0" />
              <span>
                Disabling MFA removes the extra verification step from your
                account sign-in.
              </span>
            </div>

            <div className="space-y-2">
              <Label htmlFor="disable-mfa-password">Current Password</Label>
              <Input
                id="disable-mfa-password"
                type="password"
                leftIcon="lock"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter current password"
                required
              />
            </div>

            {useRecoveryCode ? (
              <div className="space-y-2">
                <Label htmlFor="disable-mfa-recovery">Recovery code</Label>
                <Input
                  id="disable-mfa-recovery"
                  leftIcon="key-round"
                  value={recoveryCode}
                  onChange={(e) => setRecoveryCode(e.target.value)}
                  placeholder="XXXX-XXXX"
                  className="font-mono"
                />
              </div>
            ) : (
              <div className="flex flex-col items-center gap-2 py-1">
                <Label htmlFor="disable-mfa-otp-1">Authenticator code</Label>
                <OtpInput
                  id="disable-mfa-otp"
                  value={code}
                  onChange={setCode}
                />
              </div>
            )}

            <div className="text-center">
              <button
                type="button"
                onClick={() => setUseRecoveryCode((prev) => !prev)}
                className="text-xs font-medium text-primary hover:underline cursor-pointer"
              >
                {useRecoveryCode
                  ? "Use authenticator app code instead"
                  : "Use a recovery code instead"}
              </button>
            </div>
          </div>

          <ModalFooter
            onCancel={() => handleOpenChange(false)}
            cancelLabel="Cancel"
            actionLabel={isSubmitting ? "Disabling..." : "Disable MFA"}
            actionIcon="shield"
            actionType="submit"
            actionVariant="destructive"
            isSubmitting={isSubmitting}
          />
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default MfaDisableModal;
