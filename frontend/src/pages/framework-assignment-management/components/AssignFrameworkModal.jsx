/* eslint-disable react/prop-types */

import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import Icon from "@/components/custom/icon/Icon";
import { assignFrameworksToOrganizations } from "@/services/adminService";
import UserAvatar from "@/components/custom/UserAvatar";
import SubscriptionPeriodFields from "@/components/custom/modal/SubscriptionPeriodFields";
import { getCurrentLocalDateTime } from "@/utils/subscriptionPeriod";
import { ROLE_ORG_ADMIN } from "@/utils/commonUtils";
import {
  fetchOrganizationsFn,
  fetchApprovedFrameworksFn,
  DualSelectionModal,
} from "@/components/custom/modal";

export default function AssignFrameworkModal({ isOpen, onSuccess, onClose }) {
  const [period, setPeriod] = useState(() => ({
    start: getCurrentLocalDateTime(),
    end: "",
  }));
  useEffect(() => {
    if (isOpen) setPeriod({ start: getCurrentLocalDateTime(), end: "" });
  }, [isOpen]);
  const endsAt = period.end ? new Date(period.end).toISOString() : "";
  const periodValid = Boolean(endsAt && new Date(endsAt) > new Date());
  const handleAssignFrameworks = useCallback(
    async (selectedOrganizations, selectedFrameworks) => {
      const frameworkIds = selectedFrameworks.map((f) => f.id);
      const now = new Date();
      if (!endsAt || new Date(endsAt) <= now)
        throw new Error("Subscription end time must be after current time.");
      const startsAt = now.toISOString();

      const results = await Promise.allSettled(
        selectedOrganizations.map((org) =>
          assignFrameworksToOrganizations(org.id, org.tenantId, frameworkIds, {
            startsAt,
            endsAt,
          })
        )
      );

      let errorOccurred = false;
      let lastErrorMessage = "";

      results.forEach((result) => {
        if (result.status === "fulfilled") {
          const res = result.value;
          if (res?.success === false) {
            errorOccurred = true;
            lastErrorMessage = res.message || "Failed to assign framework";
            toast.error(lastErrorMessage);
          } else {
            toast.success(res?.message || "Frameworks assigned successfully");
          }
        } else {
          errorOccurred = true;
          lastErrorMessage =
            result.reason?.message || "Failed to assign framework";
          toast.error(lastErrorMessage);
          console.error(result.reason);
        }
      });

      if (errorOccurred) {
        throw new Error(lastErrorMessage || "Failed to assign frameworks");
      }

      onSuccess?.();
    },
    [endsAt, onSuccess]
  );

  const renderOrganizationRow = useCallback(
    (organization, selectedOrganizations, handleOrganizationSelect) => {
      const isSelected = selectedOrganizations.some(
        (c) => c.id === organization.id
      );
      return (
        <tr
          key={organization.id}
          onClick={() => handleOrganizationSelect(organization)}
          className={`cursor-pointer transition-all duration-200 hover:bg-muted/80 ${
            isSelected
              ? "bg-primary/10 border-l-4 border-primary"
              : "border-l-4 border-transparent"
          }`}
        >
          <td className="px-3 py-2 w-[80%]">
            <div className="flex items-center gap-2">
              <UserAvatar user={organization} />
              <div className="flex flex-col">
                <span className="font-medium text-foreground text-sm line-clamp-1">
                  {organization.name}
                </span>
                <span className="text-xs text-muted-foreground">
                  {organization.email}
                </span>
              </div>
            </div>
          </td>
        </tr>
      );
    },
    []
  );

  const renderFrameworkRow = useCallback(
    (framework, selectedFrameworks, handleFrameworkSelect) => {
      const isSelected = selectedFrameworks.some((f) => f.id === framework.id);
      return (
        <tr
          key={framework.id}
          onClick={() => handleFrameworkSelect(framework)}
          className={`cursor-pointer transition-all duration-200 hover:bg-muted/50 ${
            isSelected
              ? "bg-primary/10 border-l-4 border-primary"
              : "border-l-4 border-transparent"
          }`}
        >
          <td className="px-3 py-2 align-top">
            <div className="flex items-start gap-2">
              <div className="w-7 h-7 rounded bg-green-100 dark:bg-green-900/40 flex items-center justify-center border border-green-200 dark:border-green-800">
                <Icon
                  name="verified"
                  size="16px"
                  className="text-green-600 dark:text-green-400"
                />
              </div>
              <div className="flex flex-col min-w-0">
                <span className="font-medium text-foreground text-sm line-clamp-1">
                  {framework.frameworkName}
                </span>
                <span className="text-xs text-muted-foreground font-mono">
                  {framework.frameworkCode} version:{framework.frameworkVersion}
                </span>
              </div>
            </div>
          </td>
        </tr>
      );
    },
    []
  );

  const leftConfig = {
    title: "Select Organization",
    icon: "building",
    fetchFn: fetchOrganizationsFn,
    extraParams: { role: ROLE_ORG_ADMIN },
    errorMessage: "Failed to load organizations",
    placeholder: "Search organization...",
    renderRow: renderOrganizationRow,
  };

  const rightConfig = {
    title: "Select Approved Frameworks",
    icon: "verified",
    fetchFn: fetchApprovedFrameworksFn,
    errorMessage: "Failed to load approved frameworks",
    placeholder: "Search frameworks...",
    renderRow: renderFrameworkRow,
  };

  return (
    <DualSelectionModal
      isOpen={isOpen}
      onClose={onClose}
      onSubmit={handleAssignFrameworks}
      title="Assign Frameworks to Organization"
      description="Select organization and approved frameworks to assign access"
      icon="security"
      actionLabel={(left, right) =>
        `Assign Frameworks (${left.length} × ${right.length})`
      }
      savingLabel="Assigning..."
      leftConfig={leftConfig}
      rightConfig={rightConfig}
      formContent={
        <div className="mb-4">
          <SubscriptionPeriodFields
            start={period.start}
            end={period.end}
            onChange={(key, value) =>
              setPeriod((prev) => ({ ...prev, [key]: value }))
            }
          />
        </div>
      }
      isFormValid={periodValid}
    />
  );
}
