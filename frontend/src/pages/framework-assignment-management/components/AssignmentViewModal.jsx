/* eslint-disable react/prop-types */

import { RecordTimelineViewModal } from "@/components/custom/modal";
import {
  LABELS,
  ROLE_SUPERADMIN,
  STATUS_ASSIGNED,
  STATUS_REVOKED,
} from "@/utils/commonUtils";
import { useAuth } from "@/context/authContext/useAuth";

export default function AssignmentViewModal({ assignment, onClose }) {
  const { user } = useAuth();
  if (!assignment) return null;

  const isSuperadmin = user?.role === ROLE_SUPERADMIN;

  const getTimelineEvents = () => {
    const events = [];
    const history = assignment.assignmentHistory || [];

    history.forEach((evt, idx) => {
      if (evt.action === STATUS_ASSIGNED) {
        events.push({
          id: `assigned-${idx}`,
          title: "Framework Assigned to Organization",
          date: evt.date,
          actor: evt.by?.name,
          email: evt.by?.email,
          icon: "verified",
          color: "text-emerald-600 dark:text-emerald-400",
          bgColor: "bg-emerald-100 dark:bg-emerald-950/50",
        });
      } else if (evt.action === STATUS_REVOKED) {
        events.push({
          id: `revocation-${idx}`,
          title: "Framework Assignment Revoked",
          date: evt.date,
          actor: evt.by?.name,
          email: evt.by?.email,
          icon: "ban",
          color: "text-rose-600 dark:text-rose-400",
          bgColor: "bg-rose-100 dark:bg-rose-950/50",
        });
      } else if (evt.action === "subscription_renewed") {
        events.push({
          id: `renewed-${idx}`,
          title: "Subscription Renewed",
          date: evt.date,
          actor: evt.by?.name,
          email: evt.by?.email,
          reason: evt.details?.reason,
          icon: "refresh",
          color: "text-blue-600 dark:text-blue-400",
          bgColor: "bg-blue-100 dark:bg-blue-950/50",
        });
      } else if (!isSuperadmin) {
        // Internal membership assignments (auditor, expert) shown ONLY for Org roles
        if (evt.action?.startsWith("auditor_")) {
          const titles = {
            auditor_assigned: "Auditor Assigned",
            auditor_reassigned: "Auditor Reassigned",
            auditor_unassigned: "Auditor Unassigned",
          };
          events.push({
            id: `${evt.action}-${idx}`,
            title: titles[evt.action],
            date: evt.date,
            actor: evt.by?.name,
            email: evt.by?.email,
            description: `${evt.details?.previousAuditor?.name || evt.details?.previousAuditorId || "Unassigned"} → ${evt.details?.newAuditor?.name || evt.details?.newAuditorId || "Unassigned"}`,
            icon: "users",
            color: "text-violet-600 dark:text-violet-400",
            bgColor: "bg-violet-100 dark:bg-violet-950/50",
          });
        } else if (evt.action?.startsWith("expert_")) {
          const titles = {
            expert_assigned: "Primary Expert Assigned",
            expert_reassigned: "Primary Expert Reassigned",
            expert_unassigned: "Primary Expert Unassigned",
          };
          events.push({
            id: `${evt.action}-${idx}`,
            title: titles[evt.action],
            date: evt.date,
            actor: evt.by?.name,
            email: evt.by?.email,
            description: `${evt.details?.previousExpert?.name || evt.details?.previousExpertId || "Unassigned"} → ${evt.details?.newExpert?.name || evt.details?.newExpertId || "Unassigned"}`,
            icon: "user-check",
            color: "text-violet-600 dark:text-violet-400",
            bgColor: "bg-violet-100 dark:bg-violet-950/50",
          });
        }
      }
    });

    return events.sort((a, b) => new Date(b.date) - new Date(a.date));
  };

  const infoItems = [];
  const assignedEvents = (assignment.assignmentHistory || [])
    .filter((e) => e.action === STATUS_ASSIGNED)
    .sort((a, b) => new Date(b.date) - new Date(a.date));

  if (assignedEvents.length > 0) {
    infoItems.push({
      label: LABELS[STATUS_ASSIGNED],
      value: new Date(assignedEvents[0].date).toLocaleString(),
      icon: "clock",
    });
  }

  const leftEntity = {
    title: "Organization",
    name: assignment.organization?.name,
    email: assignment.organization?.email,
    icon: "users",
  };

  const rightEntity = {
    title: "Framework",
    name: assignment.frameworkName,
    code: assignment.frameworkCode,
    version: assignment.frameworkVersion,
    icon: "security",
  };

  return (
    <RecordTimelineViewModal
      isOpen={true}
      onClose={onClose}
      title="Framework Assignment Details"
      recordId={assignment.id}
      status={assignment.status}
      infoItems={infoItems}
      leftEntity={leftEntity}
      rightEntity={rightEntity}
      subscriptionInfo={{
        startsAt: assignment.subscriptionStartsAt,
        endsAt: assignment.subscriptionEndsAt,
        status: assignment.subscriptionStatus || assignment.status,
        history: assignment.subscriptionHistory || [],
      }}
      timelineEvents={getTimelineEvents()}
    />
  );
}
