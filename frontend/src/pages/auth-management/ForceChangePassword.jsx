/* eslint-disable react/prop-types */

import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";
import { useAuth } from "@/context/authContext/useAuth";
import { changePassword } from "@/services/authService";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import PageTitle from "@/components/custom/PageTitle";
import Icon from "@/components/custom/icon/Icon";
import { cn } from "@/lib/utils";
import {
  PASSWORD_STRENGTH_RULES,
  validateChangePasswordForm,
} from "@/utils/formValidation";

function ForceChangePassword() {
  const navigate = useNavigate();
  const { user, updateUser, logout } = useAuth();
  const [formData, setFormData] = useState({
    currentPassword: "",
    newPassword: "",
    confirmPassword: "",
  });
  const [isLoading, setIsLoading] = useState(false);
  const [showPasswords, setShowPasswords] = useState({
    current: false,
    new: false,
    confirm: false,
  });

  const togglePasswordVisibility = (field) => {
    setShowPasswords((prev) => ({
      ...prev,
      [field]: !prev[field],
    }));
  };

  const handleChange = (e) => {
    setFormData((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const errors = validateChangePasswordForm(formData);
    if (Object.keys(errors).length) {
      toast.dismiss();
      toast.error(Object.values(errors)[0]);
      return;
    }

    if (isLoading) return;
    setIsLoading(true);

    try {
      const response = await changePassword(
        formData.currentPassword,
        formData.newPassword
      );

      toast.dismiss();
      toast.success(
        response?.message || "Password changed successfully! Welcome to VORA."
      );

      // Mark needsPasswordChange as false in auth state
      updateUser({ needsPasswordChange: false });

      void navigate(ROUTES.inbox, { replace: true });
    } catch (error) {
      toast.dismiss();
      toast.error(
        error?.message || "Failed to change password. Please try again."
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="w-full max-w-md rounded border border-border bg-card p-6 sm:p-7 shadow-lg animate-in fade-in duration-500">
      <PageTitle title="Set New Password" />

      {/* Header */}
      <h1 className="text-2xl sm:text-3xl font-bold bg-primary bg-clip-text text-transparent tracking-[-0.5px] leading-[1.2] mb-1.5">
        Set New Password
      </h1>

      <p className="text-muted-foreground text-xs sm:text-sm mb-4">
        You logged in with a temporary password. Please set a new permanent
        password before continuing.
      </p>

      {/* Form */}
      <form
        className="space-y-3.5"
        onSubmit={(e) => {
          void handleSubmit(e);
        }}
      >
        {/* Temporary / Current Password */}
        <div className="space-y-1.5">
          <Label htmlFor="currentPassword">
            Temporary Password <span className="text-destructive">*</span>
          </Label>
          <div className="relative">
            <Input
              id="currentPassword"
              name="currentPassword"
              type={showPasswords.current ? "text" : "password"}
              leftIcon="lock"
              className="pr-10"
              value={formData.currentPassword}
              onChange={handleChange}
              placeholder="Enter your temporary password"
              required
            />
            <Button
              type="button"
              size="icon"
              variant="ghost"
              onClick={() => togglePasswordVisibility("current")}
              aria-label={
                showPasswords.current ? "Hide password" : "Show password"
              }
              className="absolute right-2 top-1/2 -translate-y-1/2 h-7 w-7 p-0 text-muted-foreground hover:text-foreground hover:bg-accent rounded transition-colors"
            >
              <Icon
                name={showPasswords.current ? "eye-off" : "eye"}
                size="16px"
              />
            </Button>
          </div>
        </div>

        {/* New Password */}
        <div className="space-y-1.5">
          <Label htmlFor="newPassword">
            New Password <span className="text-destructive">*</span>
          </Label>
          <div className="relative">
            <Input
              id="newPassword"
              name="newPassword"
              type={showPasswords.new ? "text" : "password"}
              leftIcon="lock"
              className="pr-10"
              value={formData.newPassword}
              onChange={handleChange}
              placeholder="Enter new password"
              required
            />
            <Button
              type="button"
              size="icon"
              variant="ghost"
              onClick={() => togglePasswordVisibility("new")}
              aria-label={showPasswords.new ? "Hide password" : "Show password"}
              className="absolute right-2 top-1/2 -translate-y-1/2 h-7 w-7 p-0 text-muted-foreground hover:text-foreground hover:bg-accent rounded transition-colors"
            >
              <Icon name={showPasswords.new ? "eye-off" : "eye"} size="16px" />
            </Button>
          </div>
        </div>

        {/* Confirm Password */}
        <div className="space-y-1.5">
          <Label htmlFor="confirmPassword">
            Confirm New Password <span className="text-destructive">*</span>
          </Label>
          <div className="relative">
            <Input
              id="confirmPassword"
              name="confirmPassword"
              type={showPasswords.confirm ? "text" : "password"}
              leftIcon="lock"
              className="pr-10"
              value={formData.confirmPassword}
              onChange={handleChange}
              placeholder="Confirm new password"
              required
            />
            <Button
              type="button"
              size="icon"
              variant="ghost"
              onClick={() => togglePasswordVisibility("confirm")}
              aria-label={
                showPasswords.confirm ? "Hide password" : "Show password"
              }
              className="absolute right-2 top-1/2 -translate-y-1/2 h-7 w-7 p-0 text-muted-foreground hover:text-foreground hover:bg-accent rounded transition-colors"
            >
              <Icon
                name={showPasswords.confirm ? "eye-off" : "eye"}
                size="16px"
              />
            </Button>
          </div>
        </div>

        {/* Password Strength Indicator */}
        {formData.newPassword && (
          <div className="p-3 bg-accent/30 rounded border border-border">
            <p className="text-xs font-medium text-foreground mb-2">
              Password Requirements:
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
              {PASSWORD_STRENGTH_RULES.map((rule) => {
                const passed = rule.test(formData.newPassword);
                return (
                  <div
                    key={rule.label}
                    className={cn(
                      "flex items-center gap-1.5 text-xs",
                      passed
                        ? "text-green-600 dark:text-green-400"
                        : "text-muted-foreground"
                    )}
                  >
                    <div
                      className={cn(
                        "w-3.5 h-3.5 rounded flex items-center justify-center shrink-0",
                        passed
                          ? "bg-green-100 dark:bg-green-900/30 text-green-600 dark:text-green-400"
                          : "bg-muted text-muted-foreground"
                      )}
                    >
                      <Icon name={passed ? "check" : "close"} size="9px" />
                    </div>
                    <span>{rule.label}</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Submit */}
        <Button
          size="lg"
          type="submit"
          disabled={isLoading}
          className="mt-2 w-full cursor-pointer"
        >
          {isLoading ? "Updating Password..." : "SET PASSWORD & CONTINUE"}
        </Button>
      </form>

      {/* Sign out link if user prefers not to proceed now */}
      <div className="mt-4 text-center text-xs text-muted-foreground">
        <span>Logged in as </span>
        <span className="font-semibold text-foreground">{user?.email}</span>
        <div className="mt-1.5">
          <button
            type="button"
            onClick={() => logout("Signed out successfully", false, null, true)}
            className="text-primary hover:underline font-medium cursor-pointer"
          >
            Sign out
          </button>
        </div>
      </div>
    </div>
  );
}

export default ForceChangePassword;
