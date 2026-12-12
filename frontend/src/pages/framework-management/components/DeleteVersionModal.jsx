/* eslint-disable react/prop-types */

import Icon from "@/components/custom/icon/Icon";
import { ConfirmModal, WarningBox } from "@/components/custom/modal";

export default function DeleteVersionModal({ version, onConfirm, onCancel }) {
  if (!version) return null;

  return (
    <ConfirmModal
      onCancel={onCancel}
      onConfirm={onConfirm}
      icon="warning"
      title="Delete Document"
      description="Confirm deletion of framework document. This action cannot be undone."
      actionLabel="Delete Document"
      savingLabel="Deleting..."
      actionIcon="delete"
    >
      <p className="text-muted-foreground text-xs leading-relaxed">
        Are you sure you want to delete{" "}
        <span className="font-semibold text-foreground">
          {version.originalFileName}
        </span>{" "}
        from this framework? This action cannot be undone.
      </p>

      <div className="bg-muted rounded p-3 border-l-4 border-red-500">
        <div className="flex items-center gap-3 mb-2">
          <div className="w-10 h-10 rounded bg-red-500/20 flex items-center justify-center text-red-600 dark:text-red-400">
            <Icon name="document" size="20px" />
          </div>
          <div className="flex-1">
            <h4 className="text-base font-semibold text-foreground m-0">
              {version.originalFileName}
            </h4>
            {version.fileType && (
              <p className="text-sm text-muted-foreground m-0">
                Type: {version.fileType.toUpperCase()}
              </p>
            )}
          </div>
        </div>
      </div>

      <WarningBox variant="info" icon="info">
        Remaining documents in this framework will remain intact. Merged
        controls may need to be re-merged after removing documents.
      </WarningBox>
    </ConfirmModal>
  );
}
