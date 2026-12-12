/* eslint-disable react/prop-types */
import Icon from "@/components/custom/icon/Icon";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { LABELS } from "@/utils/commonUtils";

export default function InboxItemDetailModal({ item, onClose, onAction }) {
  const frameworkLabel = item?.frameworkVersion
    ? `${item.frameworkName} (${item.frameworkVersion})`
    : item?.frameworkName || "";
  const rawTitle = item?.title || "";
  const modalTitle =
    item?.frameworkName && rawTitle.includes(" — ")
      ? rawTitle.split(" — ")[0].trim()
      : rawTitle;
  const modalDescription = item
    ? `${frameworkLabel} • ${item.organizationName}`
    : "";

  return (
    <Dialog
      open={Boolean(item)}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent className="max-h-[90vh] overflow-y-auto rounded sm:max-w-xl">
        {item && (
          <>
            <ModalHeader
              icon="mail"
              title={modalTitle}
              description={modalDescription}
            />
            <div className="p-2 space-y-3 text-xs">
              <p className="text-foreground/90 leading-relaxed">
                {item.description}
              </p>
              <div className="grid grid-cols-2 gap-3 rounded border border-border p-3 bg-muted/30">
                <div>
                  <span className="text-muted-foreground block">Status</span>
                  <span className="font-semibold">
                    {LABELS[item.status] || item.status.replace("_", " ")}
                  </span>
                </div>
                <div>
                  <span className="text-muted-foreground block">Priority</span>
                  <span className="font-semibold">
                    {LABELS[item.priority] || item.priority}
                  </span>
                </div>
                <div>
                  <span className="text-muted-foreground block">
                    Current Owner
                  </span>
                  <span className="font-semibold">{item.currentOwner}</span>
                </div>
                <div>
                  <span className="text-muted-foreground block">Requester</span>
                  <span className="font-semibold">{item.requester}</span>
                </div>
              </div>
              {item.blockedReason && (
                <div className="flex items-start gap-2 rounded border border-red-500/30 bg-red-500/10 p-2.5 text-red-600 dark:text-red-400">
                  <Icon
                    name="warning"
                    size="14px"
                    className="mt-0.5 shrink-0"
                  />
                  <span>{item.blockedReason}</span>
                </div>
              )}
            </div>
            <ModalFooter
              onCancel={onClose}
              cancelLabel="Close"
              actionLabel={item.actionLabel}
              actionIcon="external-link"
              actionType="button"
              onSubmit={() => onAction(item)}
            />
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
