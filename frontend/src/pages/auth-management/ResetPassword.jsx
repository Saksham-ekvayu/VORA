/* eslint-disable react/prop-types */

import { useState, useEffect } from "react";

import { Link, useNavigate } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";
import { useAuth } from "@/context/authContext/useAuth";
import { resetPassword } from "@/services/authService";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import useOtpTimer from "@/hooks/useOtpTimer";
import PageTitle from "@/components/custom/PageTitle";
import Icon from "@/components/custom/icon/Icon";
import OtpInput from "@/components/custom/OtpInput";
import { validateResetPasswordForm } from "@/utils/formValidation";

function ResetPassword() {
  const navigate = useNavigate();
  const [formData, setFormData] = useState({
    otp: "",
    newPassword: "",
    confirmPassword: "",
  });
  const [isLoading, setIsLoading] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const { getEmailForVerification, clearPendingEmail } = useAuth();

  const email = getEmailForVerification();
  const { resendCooldown, isResendOtpLoading, handleResendOTP } =
    useOtpTimer(email);

  // Redirect if no email is pending
  useEffect(() => {
    if (!email) {
      void navigate(ROUTES.auth.forgotPassword);
    }
  }, [email, navigate]);

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const errors = validateResetPasswordForm(formData);
    if (Object.keys(errors).length) {
      toast.error(Object.values(errors)[0]);
      return;
    }

    if (isLoading) return;
    setIsLoading(true);

    try {
      const response = await resetPassword({
        email,
        otp: formData.otp,
        password: formData.newPassword,
      });

      // Clear pending email
      clearPendingEmail();

      toast.success(
        response.message || "Password reset successful! Redirecting to login..."
      );

      // Navigate to login
      setTimeout(() => {
        void navigate(ROUTES.auth.login);
      }, 500);
    } catch (error) {
      console.error(
        error.message || "Failed to reset password. Please try again."
      );
      toast.error(
        error.message || "Failed to reset password. Please try again."
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="w-full max-w-md rounded border border-border bg-card p-8 shadow-lg animate-in fade-in duration-500">
      <PageTitle title="Reset Password" />
      {/* Title */}
      <h1
        className="
          text-4xl
          font-bold
          bg-primary
          bg-clip-text text-transparent
          tracking-[-1px]
          leading-[1.2]
          mb-2
        "
      >
        Reset Password
      </h1>

      <p className="text-muted-foreground mb-6">
        Enter the OTP sent to your email and create a new password
      </p>

      {/* Form */}
      <form className="space-y-5" onSubmit={handleSubmit}>
        {/* OTP */}
        <div className="space-y-2">
          <Label htmlFor="otp-1">Verification Code</Label>
          <OtpInput
            id="otp"
            value={formData.otp}
            onChange={(otp) => setFormData((prev) => ({ ...prev, otp }))}
          />
          <p className="text-xs text-muted-foreground">OTP sent to {email}</p>
        </div>

        {/* New Password */}
        <div className="space-y-2">
          <Label htmlFor="newPassword">New Password</Label>
          <div className="relative mt-1">
            <Input
              type={showNewPassword ? "text" : "password"}
              id="newPassword"
              name="newPassword"
              leftIcon="lock"
              value={formData.newPassword}
              onChange={handleChange}
              required
              placeholder="Enter new password"
              className="w-full pr-10"
            />
            <Button
              type="button"
              size="icon"
              variant="ghost"
              onClick={() => setShowNewPassword((prev) => !prev)}
              aria-label={showNewPassword ? "Hide password" : "Show password"}
              className="absolute right-2 top-1/2 -translate-y-1/2 h-7 w-7 p-0 text-muted-foreground hover:text-foreground hover:bg-accent rounded transition-colors"
            >
              <Icon name={showNewPassword ? "eye-off" : "eye"} size="16px" />
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">
            Min 8 chars, 1 uppercase, 1 lowercase, 1 number, 1 special char
          </p>
        </div>

        {/* Confirm Password */}
        <div className="space-y-2">
          <Label htmlFor="confirmPassword">Confirm Password</Label>
          <div className="relative mt-1">
            <Input
              type={showConfirmPassword ? "text" : "password"}
              id="confirmPassword"
              name="confirmPassword"
              leftIcon="lock"
              value={formData.confirmPassword}
              onChange={handleChange}
              required
              placeholder="Confirm new password"
              className="w-full pr-10"
            />
            <Button
              type="button"
              size="icon"
              variant="ghost"
              onClick={() => setShowConfirmPassword((prev) => !prev)}
              aria-label={
                showConfirmPassword ? "Hide password" : "Show password"
              }
              className="absolute right-2 top-1/2 -translate-y-1/2 h-7 w-7 p-0 text-muted-foreground hover:text-foreground hover:bg-accent rounded transition-colors"
            >
              <Icon
                name={showConfirmPassword ? "eye-off" : "eye"}
                size="16px"
              />
            </Button>
          </div>
        </div>

        {/* Button */}
        <Button
          size="lg"
          type="submit"
          disabled={isLoading}
          className="mt-4 w-full cursor-pointer"
        >
          {isLoading ? "Resetting..." : "RESET PASSWORD"}
        </Button>
      </form>

      {/* Footer */}
      <div className="mt-6 space-y-3 text-center text-sm">
        <div className="text-muted-foreground">
          Didn&apos;t receive the code?{" "}
          {resendCooldown > 0 ? (
            <span className="text-muted-foreground">
              Resend in {resendCooldown}s
            </span>
          ) : (
            <button
              className={`font-medium text-primary ${
                isResendOtpLoading
                  ? "cursor-not-allowed opacity-60"
                  : "cursor-pointer hover:underline"
              }`}
              onClick={handleResendOTP}
              disabled={isResendOtpLoading}
            >
              {isResendOtpLoading ? "Resending..." : "Resend OTP"}
            </button>
          )}
        </div>

        <div className="flex justify-center gap-6">
          <Link
            to={ROUTES.auth.login}
            className="font-medium text-primary hover:underline"
          >
            Back to Login
          </Link>
          <Link
            to={ROUTES.auth.forgotPassword}
            className="font-medium text-primary hover:underline"
          >
            Back to Forgot Password
          </Link>
        </div>
      </div>
    </div>
  );
}

export default ResetPassword;
