/* eslint-disable react/prop-types */

import { useState, useEffect, useContext } from "react";
import { updateUser } from "@/services/userService";
import PhoneInputField from "@/components/custom/PhoneInputField";
import { toast } from "sonner";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import { AuthContext } from "@/context/authContext/AuthContext";
import { useModalState } from "@/hooks/useModalState";
import { validateProfileForm } from "@/utils/formValidation";

// Helper function to format phone numbers
const formatPhoneNumber = (phone) => {
  if (!phone) return "";
  return phone.startsWith("+") ? phone : `+${phone}`;
};

function EditProfileModal({ isOpen, onClose, profileData, onUpdate }) {
  const { updateUser: updateSessionUser } = useContext(AuthContext);
  const [formData, setFormData] = useState({
    name: "",
    phone: "",
    secondaryPhone: "",
  });

  const { loading, setLoading } = useModalState();

  useEffect(() => {
    if (!profileData) return;

    setFormData({
      name: profileData?.name || "",
      phone: formatPhoneNumber(profileData?.phone),
      secondaryPhone: formatPhoneNumber(profileData?.secondaryPhone),
    });
  }, [profileData]);

  const validateForm = () => {
    const errors = validateProfileForm(formData);

    if (Object.keys(errors).length) {
      toast.error(Object.values(errors)[0]);
      return false;
    }

    return true;
  };

  const preparePayload = () => {
    return {
      name: formData.name,
      phone: formData.phone.replace(/^\+/, ""),
      secondaryPhone: formData.secondaryPhone
        ? formData.secondaryPhone.replace(/^\+/, "")
        : "",
    };
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!validateForm()) return;

    try {
      setLoading(true);
      const payload = preparePayload();
      const response = await updateUser(payload);
      const successMessage =
        response?.message || "Profile updated successfully";
      toast.success(successMessage);
      updateSessionUser({ name: formData.name, phone: payload.phone });
      onUpdate();
      onClose();
    } catch (error) {
      console.error("Error updating profile:", error);
      const errorMessage =
        error?.message || error?.data?.message || "Failed to update profile";
      toast.error(errorMessage);
    } finally {
      setLoading(false);
    }
  };

  const handleChange = (field, value) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-md">
        <ModalHeader
          icon="edit"
          title="Update Profile"
          description="Update your account identity."
        />

        <form onSubmit={handleSubmit}>
          <div className="flex flex-col gap-4 p-4">
            {/* Name */}
            <div className="space-y-1.5">
              <Label
                htmlFor="profile-name"
                className="text-xs font-bold text-muted-foreground/80"
              >
                Name <span className="text-red-500">*</span>
              </Label>
              <Input
                id="profile-name"
                type="text"
                leftIcon="user"
                value={formData.name}
                onChange={(e) => handleChange("name", e.target.value)}
                placeholder="Enter your name"
                required
              />
            </div>

            {/* Email Field - Display only, not editable */}
            <div className="space-y-1.5">
              <Label
                htmlFor="profile-email"
                className="text-xs font-bold text-muted-foreground/80"
              >
                Email Address
              </Label>
              <Input
                id="profile-email"
                type="email"
                leftIcon="mail"
                value={profileData?.email || ""}
                disabled
                className="bg-muted/50 opacity-60 cursor-not-allowed"
              />
            </div>

            {/* Phone */}
            <div className="space-y-1.5">
              <Label
                htmlFor="profile-phone"
                className="text-xs font-bold text-muted-foreground/80"
              >
                Phone Number <span className="text-red-500">*</span>
              </Label>
              <PhoneInputField
                id="profile-phone"
                value={formData.phone}
                onChange={(val) => handleChange("phone", val)}
                required
              />
            </div>

            {/* Secondary Phone */}
            <div className="space-y-1.5">
              <Label
                htmlFor="profile-secondary-phone"
                className="text-xs font-bold text-muted-foreground/80"
              >
                Secondary Phone Number
              </Label>
              <PhoneInputField
                id="profile-secondary-phone"
                value={formData.secondaryPhone}
                onChange={(val) => handleChange("secondaryPhone", val)}
              />
            </div>
          </div>

          <ModalFooter
            onCancel={onClose}
            cancelLabel="Discard"
            isSaving={loading}
            savingLabel="Updating..."
            actionLabel="Save Changes"
          />
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default EditProfileModal;
