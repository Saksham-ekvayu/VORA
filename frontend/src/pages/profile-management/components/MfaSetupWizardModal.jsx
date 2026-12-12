/* eslint-disable react/prop-types */

import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import {
  formatMfaErrorMessage,
  setupMfaApi,
  verifyMfaSetupApi,
} from "@/services/authService";
import Icon from "@/components/custom/icon/Icon";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import OtpInput from "../../../components/custom/OtpInput";
import { MFA_SETUP_STEPS } from "@/utils/commonUtils";

function MfaSetupWizardModal({ isOpen, onClose, onComplete }) {
  const [activeStep, setActiveStep] = useState(0);
  const [verificationCode, setVerificationCode] = useState("");
  const [setupData, setSetupData] = useState(null);
  const [recoveryCodes, setRecoveryCodes] = useState([]);
  const [isLoadingSetup, setIsLoadingSetup] = useState(false);
  const [isVerifying, setIsVerifying] = useState(false);
  const [setupError, setSetupError] = useState(null);
  const [isSetupExpired, setIsSetupExpired] = useState(false);

  const loadSetup = useCallback(async () => {
    try {
      setIsLoadingSetup(true);
      setSetupError(null);
      setIsSetupExpired(false);
      const res = await setupMfaApi();
      setSetupData(res?.data || null);
    } catch (err) {
      const message = formatMfaErrorMessage(
        err,
        "Failed to initialize MFA setup"
      );
      setSetupError(message);
      toast.error(message);
    } finally {
      setIsLoadingSetup(false);
    }
  }, []);

  useEffect(() => {
    if (!isOpen) return;
    void loadSetup();
  }, [isOpen, loadSetup]);

  const resetWizard = () => {
    setActiveStep(0);
    setVerificationCode("");
    setSetupData(null);
    setRecoveryCodes([]);
    setSetupError(null);
    setIsSetupExpired(false);
  };

  const handleOpenChange = (open) => {
    if (!open && !isVerifying) {
      resetWizard();
      onClose();
    }
  };

  const handleFinish = async () => {
    await onComplete?.();
    resetWizard();
    onClose();
  };

  const handleCopyManualKey = async () => {
    const rawKey = setupData?.manualKey?.replaceAll(" ", "");
    if (!rawKey) return;
    try {
      await navigator.clipboard.writeText(rawKey);
      toast.success("Setup key copied");
    } catch {
      toast.error("Unable to copy setup key");
    }
  };

  const handleCopyRecoveryCodes = async () => {
    try {
      await navigator.clipboard.writeText(recoveryCodes.join("\n"));
      toast.success("Recovery codes copied");
    } catch {
      toast.error("Unable to copy recovery codes");
    }
  };

  const handleDownloadRecoveryCodes = () => {
    const blob = new Blob([`${recoveryCodes.join("\n")}\n`], {
      type: "text/plain;charset=utf-8",
    });
    const url = globalThis.URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "vora-mfa-recovery-codes.txt";
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    globalThis.URL.revokeObjectURL(url);
  };

  const handleNext = async () => {
    if (activeStep === 0) {
      if (!setupData) return;
      setActiveStep(1);
      return;
    }

    if (activeStep === 1) {
      if (isVerifying) return;
      if (verificationCode.length !== 6) {
        toast.error("Please enter the 6-digit authenticator code");
        return;
      }
      try {
        setIsVerifying(true);
        setIsSetupExpired(false);
        const res = await verifyMfaSetupApi(verificationCode);
        setRecoveryCodes(res?.data?.recoveryCodes || []);
        setActiveStep(2);
        toast.success(res?.message || "Two-factor authentication enabled");
      } catch (err) {
        const message = formatMfaErrorMessage(err, "Invalid verification code");
        if (err?.status === 400 && /expired/i.test(err?.message || "")) {
          setIsSetupExpired(true);
        }
        toast.error(message);
      } finally {
        setIsVerifying(false);
      }
      return;
    }

    await handleFinish();
  };

  const handleBack = () => {
    if (activeStep === 1) {
      setActiveStep(0);
      return;
    }
    handleOpenChange(false);
  };

  let actionLabel = "Next";
  if (activeStep === 1) {
    actionLabel = isVerifying ? "Verifying..." : "Verify & Enable";
  } else if (activeStep === MFA_SETUP_STEPS.length - 1) {
    actionLabel = "Done";
  }

  return (
    <Dialog open={isOpen} onOpenChange={handleOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto rounded sm:max-w-2xl">
        <ModalHeader
          icon="shield-check"
          title="Enable Multi-Factor Authentication (MFA)"
          description="Protect your account with a time-based one-time password (TOTP) authenticator app."
        />

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void handleNext();
          }}
        >
          <div className="space-y-4 p-2">
            <div className="border-b border-border pb-4">
              <div className="relative flex items-start justify-between rounded-lg border border-border/70 bg-muted/20 px-4 py-3">
                {MFA_SETUP_STEPS.map((step, index) => {
                  const isComplete = index < activeStep;
                  const isActive = index === activeStep;
                  const hasNext = index < MFA_SETUP_STEPS.length - 1;

                  let nodeClass =
                    "border-border bg-background text-muted-foreground";
                  if (isComplete) {
                    nodeClass =
                      "border-primary bg-primary text-primary-foreground shadow-xs";
                  } else if (isActive) {
                    nodeClass =
                      "border-primary bg-primary text-primary-foreground ring-4 ring-primary/15 shadow-sm";
                  }

                  let labelClass = "text-muted-foreground";
                  if (isActive) {
                    labelClass =
                      "rounded-full bg-primary/10 px-2.5 py-0.5 font-semibold text-primary";
                  } else if (isComplete) {
                    labelClass = "font-medium text-foreground";
                  }

                  return (
                    <div
                      key={step.number}
                      className="relative flex flex-1 flex-col items-center gap-2"
                    >
                      {hasNext && (
                        <span
                          aria-hidden="true"
                          className={`absolute top-4 left-1/2 h-0.5 w-full transition-colors duration-300 ${
                            isComplete ? "bg-primary" : "bg-border"
                          }`}
                        />
                      )}
                      <span
                        className={`relative z-10 flex h-8 w-8 items-center justify-center rounded-full border text-xs font-bold transition-all duration-200 ${nodeClass}`}
                      >
                        {isComplete ? (
                          <Icon name="check" size="14px" />
                        ) : (
                          index + 1
                        )}
                      </span>
                      <span
                        className={`text-center text-xs transition-colors ${labelClass}`}
                      >
                        {step.label}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            {activeStep === 0 && (
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="flex min-h-52 flex-col items-center justify-center gap-2 rounded border border-dashed border-border bg-muted/20 p-4 text-center">
                  {isLoadingSetup && <LoadingSpinner />}
                  {!isLoadingSetup && setupError && (
                    <p className="text-xs text-destructive">{setupError}</p>
                  )}
                  {!isLoadingSetup &&
                    !setupError &&
                    setupData?.qrCodeDataUrl && (
                      <img
                        src={setupData.qrCodeDataUrl}
                        alt="MFA Authenticator QR Code"
                        className="h-44 w-44 rounded border border-border bg-white p-2"
                      />
                    )}
                </div>
                <div className="flex flex-col justify-center gap-3">
                  <div>
                    <h3 className="font-semibold text-foreground">
                      Connect your authenticator app
                    </h3>
                    <p className="mt-1 text-sm text-muted-foreground">
                      Open Google Authenticator, Microsoft Authenticator, or
                      another compatible app and scan the setup QR code.
                    </p>
                  </div>
                  <div className="space-y-2 rounded border border-border bg-muted/20 p-3">
                    <p className="text-xs font-semibold text-foreground">
                      Can&apos;t scan the code?
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Enter this setup key manually in your authenticator app:
                    </p>
                    <div className="flex items-center justify-between gap-2 rounded border border-border bg-background px-2.5 py-1.5">
                      <code className="font-mono text-xs font-semibold tracking-wider text-foreground break-all">
                        {setupData?.manualKey || "—"}
                      </code>
                      <Button
                        type="button"
                        variant="ghost"
                        size="xs"
                        onClick={handleCopyManualKey}
                        disabled={!setupData?.manualKey}
                        title="Copy setup key"
                      >
                        <Icon name="copy" size="13px" />
                        Copy
                      </Button>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {activeStep === 1 && (
              <div className="flex flex-col items-center justify-center gap-4 rounded-lg border border-border bg-muted/20 px-6 py-6 text-center">
                <div className="flex h-11 w-11 items-center justify-center rounded-full bg-primary/10 text-primary">
                  <Icon name="shield-check" size="22px" />
                </div>
                <div>
                  <h3 className="font-semibold text-foreground">
                    Verify setup
                  </h3>
                  <p className="mt-1 text-sm text-muted-foreground">
                    Enter the six-digit code shown in your authenticator app.
                  </p>
                </div>
                <div className="flex flex-col items-center gap-2">
                  <Label htmlFor="mfa-preview-code-1">Authenticator code</Label>
                  <OtpInput
                    id="mfa-preview-code"
                    value={verificationCode}
                    onChange={setVerificationCode}
                  />
                </div>
                {isSetupExpired && (
                  <div className="flex flex-col items-center gap-2 rounded border border-amber-200 bg-amber-50/70 px-4 py-2.5 text-xs text-amber-800 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-300">
                    <span>
                      Your setup QR code has expired. Restart setup to generate
                      a new one.
                    </span>
                    <Button
                      type="button"
                      variant="outline"
                      size="xs"
                      onClick={() => {
                        setVerificationCode("");
                        setActiveStep(0);
                        void loadSetup();
                      }}
                    >
                      <Icon name="refresh" size="13px" />
                      Restart Setup
                    </Button>
                  </div>
                )}
              </div>
            )}

            {activeStep === 2 && (
              <div className="space-y-3 py-2">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold text-foreground">
                      Save recovery codes
                    </h3>
                    <p className="mt-1 text-sm text-muted-foreground">
                      Recovery codes can help you access your account if your
                      authenticator device is unavailable.
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={handleCopyRecoveryCodes}
                    >
                      <Icon name="copy" size="14px" />
                      Copy All
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={handleDownloadRecoveryCodes}
                    >
                      <Icon name="download" size="14px" />
                      Download
                    </Button>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {recoveryCodes.map((code) => (
                    <div
                      key={code}
                      className="rounded border border-border bg-muted/20 px-2 py-2 text-center font-mono text-xs font-semibold text-foreground"
                    >
                      {code}
                    </div>
                  ))}
                </div>
                <p className="text-xs text-muted-foreground">
                  Save these codes in a secure place—they will only be shown
                  once.
                </p>
              </div>
            )}
          </div>

          <ModalFooter
            onCancel={handleBack}
            cancelLabel={activeStep === 1 ? "Back" : "Cancel"}
            actionLabel={actionLabel}
            actionIcon={
              activeStep === MFA_SETUP_STEPS.length - 1
                ? "check"
                : "arrow-right"
            }
            actionType="submit"
            isSubmitting={isVerifying}
          />
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default MfaSetupWizardModal;
