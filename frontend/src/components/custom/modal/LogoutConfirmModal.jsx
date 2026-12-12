/* eslint-disable react/prop-types */

import ConfirmModal from "./ConfirmModal";

export default function LogoutConfirmModal({ open, onCancel, onConfirm }) {
  return (
    <ConfirmModal
      open={open}
      onCancel={onCancel}
      onConfirm={onConfirm}
      icon="power"
      title="Confirm Logout"
      description="Are you sure you want to log out of your VORA account?"
      actionLabel="Logout"
      savingLabel="Logging out..."
      actionIcon="power"
      actionVariant="destructive"
      maxWidth="lg:max-w-md"
    >
      <p className="text-sm text-muted-foreground">
        You will be signed out of your current session and redirected to the
        login page.
      </p>
    </ConfirmModal>
  );
}
