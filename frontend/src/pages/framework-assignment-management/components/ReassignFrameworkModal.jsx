/* eslint-disable react/prop-types */
import { useEffect, useState } from "react";
import { toast } from "sonner";
import Icon from "@/components/custom/icon/Icon";
import SubscriptionPeriodFields from "@/components/custom/modal/SubscriptionPeriodFields";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { useModalState } from "@/hooks/useModalState";
import { getCurrentLocalDateTime } from "@/utils/subscriptionPeriod";

export default function ReassignFrameworkModal({
  isOpen,
  assignment,
  onClose,
  onSubmit,
}) {
  const [period, setPeriod] = useState({ start: "", end: "" });
  const { loading: saving, setLoading: setSaving } = useModalState();

  useEffect(() => {
    if (isOpen) setPeriod({ start: getCurrentLocalDateTime(), end: "" });
  }, [isOpen, assignment?.id]);

  const handleSubmit = async () => {
    if (!period.end) {
      toast.error("Choose a subscription end time.");
      return;
    }
    const now = new Date();
    const endsAt = new Date(period.end);
    if (Number.isNaN(endsAt.getTime()) || now >= endsAt) {
      toast.error("Subscription end time must be after current time.");
      return;
    }

    setSaving(true);
    try {
      await onSubmit({
        startsAt: now.toISOString(),
        endsAt: endsAt.toISOString(),
      });
      onClose();
    } catch (err) {
      toast.error(err?.message || "Failed to reassign framework.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="lg:max-w-2xl">
        <ModalHeader
          icon="sync-alt"
          title="Reassign Framework"
          description="Set a new subscription period to restore this assignment."
        />
        <div className="p-4 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="rounded border bg-card p-3">
              <div className="flex items-start gap-2">
                <div className="rounded bg-primary/10 p-1.5 text-primary flex">
                  <Icon name="users" size="16px" />
                </div>
                <div className="min-w-0">
                  <p className="text-[10px] font-medium text-muted-foreground">
                    Organization
                  </p>
                  <p className="truncate text-sm font-semibold text-foreground">
                    {assignment?.organization?.name || "Organization"}
                  </p>
                  {assignment?.organization?.email && (
                    <p className="truncate text-xs text-muted-foreground">
                      {assignment.organization.email}
                    </p>
                  )}
                </div>
              </div>
            </div>
            <div className="rounded border bg-card p-3">
              <div className="flex items-start gap-2">
                <div className="rounded bg-secondary/10 p-1.5 text-secondary flex">
                  <Icon name="security" size="16px" />
                </div>
                <div className="min-w-0">
                  <p className="text-[10px] font-medium text-muted-foreground">
                    Framework
                  </p>
                  <p className="truncate text-sm font-semibold text-foreground">
                    {assignment?.frameworkName || "Framework"}
                  </p>
                  <p className="truncate text-xs text-muted-foreground">
                    {[assignment?.frameworkCode, assignment?.frameworkVersion]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                </div>
              </div>
            </div>
          </div>
          <SubscriptionPeriodFields
            start={period.start}
            end={period.end}
            onChange={(key, value) =>
              setPeriod((current) => ({ ...current, [key]: value }))
            }
          />
        </div>
        <ModalFooter
          onCancel={onClose}
          onSubmit={handleSubmit}
          isSaving={saving}
          savingLabel="Reassigning..."
          actionLabel="Reassign Framework"
          actionIcon="sync-alt"
          actionType="button"
          isActionDisabled={!period.start || !period.end}
        />
      </DialogContent>
    </Dialog>
  );
}
