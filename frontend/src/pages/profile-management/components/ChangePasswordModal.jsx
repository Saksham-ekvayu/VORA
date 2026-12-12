/* eslint-disable react/prop-types */

import { useState } from "react";
import { useModalState } from "@/hooks/useModalState";
import { changePassword } from "@/services/authService";
import Icon from "@/components/custom/icon/Icon";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent } from "@/components/ui/dialog";

import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import {
  PASSWORD_STRENGTH_RULES,
  validateChangePasswordForm,
  validatePasswordStrength,
} from "@/utils/formValidation";

function ChangePasswordModal({ isOpen, onClose }) {
  const [formData, setFormData] = useState({
    currentPassword: "",
    newPassword: "",
    confirmPassword: "",
  });
  const { loading, setLoading } = useModalState();
  const [showPasswords, setShowPasswords] = useState({
    current: false,
    new: false,
    confirm: false,
  });

  const isPasswordValid = !validatePasswordStrength(formData.newPassword);

  const handleSubmit = async (e) => {
    e.preventDefault();

    const errors = validateChangePasswordForm(formData);
    if (Object.keys(errors).length) {
      return toast.error(Object.values(errors)[0]);
    }

    if (loading) return;
    try {
      setLoading(true);

      const result = await changePassword(
        formData.currentPassword,
        formData.newPassword
      );

      toast.dismiss();
      toast.success(result.message);

      onClose();
    } catch (error) {
      toast.dismiss();
      toast.error(error?.message);
    } finally {
      setLoading(false);
    }
  };

  const handleChange = (field, value) => {
    setFormData((prev) => ({
      ...prev,
      [field]: value,
    }));
  };

  const togglePasswordVisibility = (field) => {
    setShowPasswords((prev) => ({
      ...prev,
      [field]: !prev[field],
    }));
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        <ModalHeader
          icon="key"
          title="Change Password"
          description="Update your account password with a new secure password"
        />

        <form onSubmit={handleSubmit}>
          <div className="flex flex-col gap-4 p-3">
            {/* Current Password */}
            <div className="space-y-1.5">
              <Label htmlFor="current-password">
                Current Password <span className="required">*</span>
              </Label>
              <div className="relative">
                <Input
                  id="current-password"
                  type={showPasswords.current ? "text" : "password"}
                  leftIcon="lock"
                  className="pr-12"
                  value={formData.currentPassword}
                  onChange={(e) =>
                    handleChange("currentPassword", e.target.value)
                  }
                  placeholder="Enter current password"
                  required
                />
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  onClick={() => togglePasswordVisibility("current")}
                  className="absolute right-2 top-1/2 -translate-y-1/2 h-7 w-7 p-0 hover:bg-accent rounded transition-colors"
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
              <Label htmlFor="new-password">
                New Password <span className="required">*</span>
              </Label>
              <div className="relative">
                <Input
                  id="new-password"
                  type={showPasswords.new ? "text" : "password"}
                  leftIcon="lock"
                  className="pr-12"
                  value={formData.newPassword}
                  onChange={(e) => handleChange("newPassword", e.target.value)}
                  placeholder="Enter new password"
                  required
                />
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  onClick={() => togglePasswordVisibility("new")}
                  className="absolute right-2 top-1/2 -translate-y-1/2 h-7 w-7 p-0 hover:bg-accent rounded transition-colors"
                >
                  <Icon
                    name={showPasswords.new ? "eye-off" : "eye"}
                    size="16px"
                  />
                </Button>
              </div>
              <p className="text-xs text-muted-foreground">
                Password must be at least 8 characters long and meet all
                requirements below
              </p>
            </div>

            {/* Confirm Password */}
            <div className="space-y-1.5">
              <Label htmlFor="confirm-password">
                Confirm New Password <span className="required">*</span>
              </Label>
              <div className="relative">
                <Input
                  id="confirm-password"
                  type={showPasswords.confirm ? "text" : "password"}
                  leftIcon="lock"
                  className="pr-12"
                  value={formData.confirmPassword}
                  onChange={(e) =>
                    handleChange("confirmPassword", e.target.value)
                  }
                  placeholder="Confirm new password"
                  required
                />
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  onClick={() => togglePasswordVisibility("confirm")}
                  className="absolute right-2 top-1/2 -translate-y-1/2 h-7 w-7 p-0 hover:bg-accent rounded transition-colors"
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
              <div className="p-4 bg-accent/30 rounded border border-border">
                <p className="text-sm font-medium text-foreground mb-3">
                  Password Requirements:
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {PASSWORD_STRENGTH_RULES.map((rule) => (
                    <div
                      key={rule.label}
                      className={cn(
                        "flex items-center gap-2 text-xs",
                        rule.test(formData.newPassword)
                          ? "text-green-600 dark:text-green-400"
                          : "text-muted-foreground"
                      )}
                    >
                      <div
                        className={cn(
                          "w-4 h-4 rounded flex items-center justify-center shrink-0",
                          rule.test(formData.newPassword)
                            ? "bg-green-100 dark:bg-green-900/30 text-green-600 dark:text-green-400"
                            : "bg-muted text-muted-foreground"
                        )}
                      >
                        <Icon
                          name={
                            rule.test(formData.newPassword) ? "check" : "close"
                          }
                          size="10px"
                        />
                      </div>
                      <span>{rule.label}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          <ModalFooter
            onCancel={onClose}
            isSaving={loading}
            isActionDisabled={!isPasswordValid}
            savingLabel="Changing..."
            actionLabel="Change Password"
          />
        </form>
      </DialogContent>
    </Dialog>
  );
}
export default ChangePasswordModal;
