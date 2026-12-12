/* eslint-disable react/prop-types */

import { useState } from "react";
import { toast } from "sonner";
import {
  formatMfaErrorMessage,
  regenerateMfaRecoveryCodesApi,
} from "@/services/authService";
import Icon from "@/components/custom/icon/Icon";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import OtpInput from "@/components/custom/OtpInput";

function MfaRecoveryCodesModal({ isOpen, onClose, onSuccess }) {
  const [step, setStep] = useState("verify");
  const [code, setCode] = useState("");
  const [recoveryCodes, setRecoveryCodes] = useState([]);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const resetState = () => {
    setStep("verify");
    setCode("");
    setRecoveryCodes([]);
  };

  const handleOpenChange = (open) => {
    if (!open && !isSubmitting) {
      resetState();
      onClose();
    }
  };

  const handleRegenerate = async () => {
    if (isSubmitting) return;
    if (code.length !== 6) {
      toast.error("Please enter the 6-digit authenticator code");
      return;
    }

    try {
      setIsSubmitting(true);
      const res = await regenerateMfaRecoveryCodesApi(code);
      const codes = res?.data?.recoveryCodes || [];
      setRecoveryCodes(codes);
      setStep("codes");
      toast.success(res?.message || "New recovery codes generated");
      await onSuccess?.();
    } catch (err) {
      toast.error(
        formatMfaErrorMessage(err, "Failed to regenerate recovery codes")
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCopyAll = async () => {
    try {
      await navigator.clipboard.writeText(recoveryCodes.join("\n"));
      toast.success("Recovery codes copied");
    } catch {
      toast.error("Unable to copy recovery codes");
    }
  };

  const handleDownload = () => {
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

  return (
    <Dialog open={isOpen} onOpenChange={handleOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto rounded sm:max-w-lg">
        <ModalHeader
          icon="key-round"
          title="Regenerate Recovery Codes"
          description="Generating new recovery codes invalidates any previously saved codes."
        />

        {step === "verify" ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void handleRegenerate();
            }}
          >
            <div className="p-2">
              <div className="flex flex-col items-center justify-center gap-3 rounded border border-border bg-muted/20 px-4 py-5 text-center">
                <p className="text-sm text-muted-foreground">
                  Enter your 6-digit authenticator code to generate a new set of
                  recovery codes.
                </p>
                <Label htmlFor="regen-mfa-otp-1">Authenticator code</Label>
                <OtpInput id="regen-mfa-otp" value={code} onChange={setCode} />
              </div>
            </div>

            <ModalFooter
              onCancel={() => handleOpenChange(false)}
              cancelLabel="Cancel"
              actionLabel={
                isSubmitting ? "Generating..." : "Generate New Codes"
              }
              actionIcon="refresh"
              actionType="submit"
              isSubmitting={isSubmitting}
            />
          </form>
        ) : (
          <div>
            <div className="space-y-4 p-2">
              <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-xs text-amber-800 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-300">
                <Icon name="warning" size="16px" className="mt-0.5 shrink-0" />
                <span>
                  Save these codes now. For your security, they will only be
                  shown once.
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {recoveryCodes.map((item) => (
                  <div
                    key={item}
                    className="rounded border border-border bg-muted/20 px-2 py-2 text-center font-mono text-xs font-semibold text-foreground"
                  >
                    {item}
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap items-center justify-end gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleCopyAll}
                >
                  <Icon name="copy" size="14px" />
                  Copy All
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleDownload}
                >
                  <Icon name="download" size="14px" />
                  Download (.txt)
                </Button>
              </div>
            </div>
            <ModalFooter
              onCancel={() => handleOpenChange(false)}
              cancelLabel="Close"
              onSubmit={() => handleOpenChange(false)}
              actionLabel="Done"
              actionIcon="check"
              actionType="button"
            />
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

export default MfaRecoveryCodesModal;
