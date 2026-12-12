/* eslint-disable react/prop-types */

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import Icon from "@/components/custom/icon/Icon";
import OtpInput from "@/components/custom/OtpInput";
import PageTitle from "@/components/custom/PageTitle";

function TwoFactorChallengeCard({
  email,
  onVerify,
  onBack,
  isLoading = false,
}) {
  const [useRecoveryCode, setUseRecoveryCode] = useState(false);
  const [code, setCode] = useState("");
  const [recoveryCode, setRecoveryCode] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    if (isLoading) return;
    onVerify?.({
      useRecoveryCode,
      code: useRecoveryCode ? recoveryCode.trim() : code,
    });
  };

  return (
    <div className="w-full max-w-md rounded border border-border bg-card p-8 shadow-lg animate-in fade-in duration-500">
      <PageTitle title="Two-Factor Verification" />

      <div className="mb-4 flex h-11 w-11 items-center justify-center rounded bg-primary/10 text-primary">
        <Icon name="shield-check" size="24px" />
      </div>

      <h1 className="text-2xl font-bold tracking-tight text-foreground mb-1">
        Two-Factor Authentication
      </h1>
      <p className="text-sm text-muted-foreground mb-6">
        {useRecoveryCode
          ? "Enter one of your backup recovery codes to sign in"
          : "Enter the 6-digit code from your authenticator app"}
        {email ? ` for ${email}` : ""}.
      </p>

      <form className="space-y-5" onSubmit={handleSubmit}>
        {useRecoveryCode ? (
          <div className="space-y-2">
            <Label htmlFor="mfa-recovery-code">Recovery Code</Label>
            <Input
              id="mfa-recovery-code"
              type="text"
              leftIcon="key-round"
              value={recoveryCode}
              onChange={(e) => setRecoveryCode(e.target.value)}
              placeholder="XXXX-XXXX"
              className="font-mono"
              required
            />
          </div>
        ) : (
          <div className="space-y-2">
            <Label htmlFor="mfa-login-otp-1">Authenticator Code</Label>
            <OtpInput id="mfa-login-otp" value={code} onChange={setCode} />
          </div>
        )}

        <div className="flex items-center justify-between text-xs">
          <button
            type="button"
            onClick={() => setUseRecoveryCode((prev) => !prev)}
            className="font-medium text-primary hover:underline cursor-pointer"
          >
            {useRecoveryCode
              ? "Use authenticator app code"
              : "Use a recovery code"}
          </button>
          <button
            type="button"
            onClick={onBack}
            className="inline-flex items-center gap-1 text-muted-foreground hover:text-foreground cursor-pointer"
          >
            <Icon name="chevron-left" size="14px" />
            Back to login
          </button>
        </div>

        <Button
          type="submit"
          disabled={isLoading}
          className="w-full py-2.5 px-4 bg-primary text-primary-foreground font-semibold rounded shadow-md hover:shadow-lg transition-all duration-300 cursor-pointer"
        >
          {isLoading ? "VERIFYING..." : "VERIFY & SIGN IN"}
        </Button>
      </form>
    </div>
  );
}

export default TwoFactorChallengeCard;
