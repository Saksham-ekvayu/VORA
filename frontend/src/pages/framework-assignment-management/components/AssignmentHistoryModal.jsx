/* eslint-disable react/prop-types */

import { Dialog, DialogContent } from "@/components/ui/dialog";
import { ModalHeader } from "@/components/custom/modal";
import Icon from "@/components/custom/icon/Icon";
import UserMiniCard from "@/components/custom/UserMiniCard";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { LABELS, STATUS_ASSIGNED, STATUS_REVOKED } from "@/utils/commonUtils";
import DataTable from "@/components/data-table/DataTable";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

/**
 * AssignmentHistoryModal Component - Shows assignment and revocation history
 *
 * @param {Object} framework - Framework assignment data
 * @param {Function} onClose - Close handler
 */
function getMembershipRole(type) {
  if (type.startsWith("expert_")) return "Primary Expert";
  if (type.startsWith("auditor_")) return "Primary Auditor";
  if (type.startsWith("it_admin_")) return "Primary IT Admin";
  if (
    type.startsWith("specialist_") ||
    type.startsWith("framework_specialist_") ||
    type.startsWith("org_framework_specialist_")
  ) {
    return "Primary Framework Specialist";
  }
  return "Assignment";
}

function getPreviousMember(event) {
  const isReassignedOrUnassigned =
    event.type.endsWith("_reassigned") || event.type.endsWith("_unassigned");
  if (!isReassignedOrUnassigned) return null;

  if (event.type.startsWith("expert_")) return event.details.previousExpert;
  if (event.type.startsWith("it_admin_")) return event.details.previousItAdmin;
  if (
    event.type.startsWith("specialist_") ||
    event.type.startsWith("framework_specialist_") ||
    event.type.startsWith("org_framework_specialist_")
  ) {
    return event.details.previousOrgFrameworkSpecialist;
  }
  return event.details.previousAuditor;
}

function getNewMember(event) {
  if (event.type.startsWith("expert_")) return event.details.newExpert;
  if (event.type.startsWith("it_admin_")) return event.details.newItAdmin;
  if (
    event.type.startsWith("specialist_") ||
    event.type.startsWith("framework_specialist_") ||
    event.type.startsWith("org_framework_specialist_")
  ) {
    return event.details.newOrgFrameworkSpecialist;
  }
  return event.details.newAuditor;
}

export default function AssignmentHistoryModal({ framework, onClose }) {
  if (!framework) return null;

  const allHistory = framework.assignmentHistory || [];
  const assignmentHistory = allHistory.filter(
    (event) => !event.action?.startsWith("subscription_")
  );

  // Build assignment history without subscription lifecycle events.
  let history = [];

  if (assignmentHistory.length > 0) {
    history = assignmentHistory.map((evt, index) => {
      const presentation = getEventPresentation(evt.action);
      return {
        id: `${evt.action}-${evt.date}-${index}`,
        type: evt.action,
        date: new Date(evt.date),
        user: evt.by,
        details: evt.details || {},
        label:
          {
            assigned: LABELS[STATUS_ASSIGNED],
            revoked: LABELS[STATUS_REVOKED],
            auditor_assigned: "Auditor Assigned",
            auditor_reassigned: "Auditor Reassigned",
            auditor_unassigned: "Auditor Unassigned",
            expert_assigned: "Expert Assigned",
            expert_reassigned: "Expert Reassigned",
            expert_unassigned: "Expert Unassigned",
            it_admin_assigned: "IT Admin Assigned",
            it_admin_reassigned: "IT Admin Reassigned",
            it_admin_unassigned: "IT Admin Unassigned",
            specialist_assigned: "Framework Specialist Assigned",
            specialist_reassigned: "Framework Specialist Reassigned",
            specialist_unassigned: "Framework Specialist Unassigned",
            framework_specialist_assigned: "Framework Specialist Assigned",
            framework_specialist_reassigned: "Framework Specialist Reassigned",
            framework_specialist_unassigned: "Framework Specialist Unassigned",
            org_framework_specialist_assigned: "Framework Specialist Assigned",
            org_framework_specialist_reassigned:
              "Framework Specialist Reassigned",
            org_framework_specialist_unassigned:
              "Framework Specialist Unassigned",
            finalization_submitted: "Submitted for Expert Approval",
            auditor_approved: "Auditor Approved Framework",
            expert_approved: "Expert Approved Framework",
          }[evt.action] || evt.action,
        ...presentation,
      };
    });
  } else {
    // Fallback for older data that doesn't have assignmentHistory
    if (framework.assignment?.assignedAt) {
      history.push({
        id: `assigned-${framework.assignment.assignedAt}`,
        type: STATUS_ASSIGNED,
        date: new Date(framework.assignment.assignedAt),
        user: framework.assignment.assignedBy,
        label: LABELS[STATUS_ASSIGNED],
        icon: "verified",
        color: "text-green-600 dark:text-green-400",
      });
    }

    if (framework.revocation?.revokedAt) {
      history.push({
        id: `revoked-${framework.revocation.revokedAt}`,
        type: STATUS_REVOKED,
        date: new Date(framework.revocation.revokedAt),
        user: framework.revocation.revokedBy,
        label: LABELS[STATUS_REVOKED],
        icon: "close-circle",
        color: "text-red-600 dark:text-red-400",
      });
    }
  }

  // Sort by date descending (latest first)
  history.sort((a, b) => b.date - a.date);

  const subscriptionEvents = [
    ...allHistory
      .filter((event) => event.action?.startsWith("subscription_"))
      .map((event, index) => ({
        id: `subscription-event-${event.action}-${event.date}-${index}`,
        label: event.action.replace("subscription_", "").replaceAll("_", " "),
        date: event.date,
        startsAt: event.details?.startsAt,
        endsAt: event.details?.endsAt,
        reason: event.details?.reason,
      })),
    ...(framework.subscriptionHistory || []).map((term, index) => ({
      id: `subscription-term-${term.startsAt || "start"}-${term.endsAt || "end"}-${index}`,
      label: "Previous subscription term",
      date: term.renewedAt || term.endsAt || term.startsAt,
      startsAt: term.startsAt,
      endsAt: term.endsAt,
      reason: term.reason,
      status: term.status,
    })),
  ];

  const hasCurrentTermEntry = subscriptionEvents.some(
    (item) =>
      item.startsAt === framework.subscriptionStartsAt &&
      item.endsAt === framework.subscriptionEndsAt
  );

  if (
    !hasCurrentTermEntry &&
    (framework.subscriptionStartsAt || framework.subscriptionEndsAt)
  ) {
    subscriptionEvents.push({
      id: "subscription-current-term",
      label: "assigned",
      date: framework.subscriptionStartsAt || framework.assignedAt,
      startsAt: framework.subscriptionStartsAt,
      endsAt: framework.subscriptionEndsAt,
      reason: "Initial subscription term assigned.",
      status: framework.subscriptionStatus || "active",
    });
  }

  const subscriptionHistory = subscriptionEvents.toSorted(
    (a, b) => new Date(b.date || 0) - new Date(a.date || 0)
  );

  const subscriptionColumns = [
    {
      key: "label",
      label: "Event",
      sortable: false,
      render: (label) => (
        <span className="font-semibold capitalize text-primary">{label}</span>
      ),
    },
    {
      key: "date",
      label: "Event Date",
      sortable: false,
      render: (date) => (date ? formatDateWithMonthNameAndTime(date) : "—"),
    },
    {
      key: "period",
      label: "Subscription Period",
      sortable: false,
      render: (_, event) => (
        <span className="whitespace-nowrap text-sm">
          {event.startsAt
            ? formatDateWithMonthNameAndTime(event.startsAt)
            : "Not set"}
          {" → "}
          {event.endsAt
            ? formatDateWithMonthNameAndTime(event.endsAt)
            : "Not set"}
        </span>
      ),
    },
    {
      key: "details",
      label: "Details",
      sortable: false,
      render: (_, event) => (
        <div className="max-w-xs text-sm text-muted-foreground">
          {event.status && (
            <span className="mr-2 capitalize">{event.status}</span>
          )}
          {event.reason || "—"}
        </div>
      ),
    },
  ];

  const currentMembers = [
    {
      id: "primary_auditor",
      role: "Primary Auditor",
      member: framework.primaryAuditor || framework.assignedAuditor,
      membership: framework.primaryAuditorMembership,
    },
    {
      id: "primary_expert",
      role: "Primary Expert",
      member: framework.primaryExpert,
      membership: framework.primaryExpertMembership,
    },
    {
      id: "primary_it_admin",
      role: "Primary IT Admin",
      member: framework.primaryItAdmin,
      membership: framework.primaryItAdminMembership,
    },
    {
      id: "primary_specialist",
      role: "Primary Framework Specialist",
      member: framework.primaryOrgFrameworkSpecialist,
      membership: framework.primaryOrgFrameworkSpecialistMembership,
    },
  ];
  const assignedMembersCount = currentMembers.filter(
    (item) => item.member?.id || item.member?.name || item.member?.email
  ).length;

  const currentMemberColumns = [
    {
      key: "role",
      label: "Role",
      sortable: false,
      render: (role) => (
        <span className="text-sm font-medium text-foreground">{role}</span>
      ),
    },
    {
      key: "member",
      label: "Member",
      sortable: false,
      render: (member) => <AuditorTableCell auditor={member} />,
    },
    {
      key: "status",
      label: "Status",
      sortable: false,
      render: (_, row) => {
        const isAssigned = Boolean(
          row.member?.id || row.member?.name || row.member?.email
        );
        return (
          <span
            className={`inline-flex items-center rounded px-2 py-0.5 text-xs font-medium ${
              isAssigned
                ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400"
                : "bg-muted text-muted-foreground"
            }`}
          >
            {isAssigned ? "Active" : "Unassigned"}
          </span>
        );
      },
    },
    {
      key: "assignedOn",
      label: "Assigned On",
      sortable: false,
      render: (_, row) => (
        <span className="text-sm text-muted-foreground">
          {row.membership?.effectiveFrom
            ? formatDateWithMonthNameAndTime(row.membership.effectiveFrom)
            : "—"}
        </span>
      ),
    },
    {
      key: "reason",
      label: "Reason",
      sortable: false,
      render: (_, row) => (
        <span className="max-w-xs text-sm text-muted-foreground">
          {row.membership?.reason || "—"}
        </span>
      ),
    },
  ];

  const columns = [
    {
      key: "label",
      label: "Event / Date",
      sortable: false,
      render: (label, event) => (
        <div className="flex min-w-52 items-center gap-2">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center overflow-hidden rounded border border-border/50 bg-muted">
            <Icon name={event.icon} size="16px" className={event.color} />
          </div>
          <div className="flex min-w-0 flex-col">
            <span className={`font-semibold ${event.color}`}>{label}</span>
            <span className="text-xs text-muted-foreground">
              {formatDateWithMonthNameAndTime(event.date)}
            </span>
          </div>
        </div>
      ),
    },
    {
      key: "user",
      label: "Action By",
      sortable: false,
      render: (user) =>
        user ? (
          <div className="min-w-48">
            <UserMiniCard
              name={user.name || user.id || "Unknown user"}
              email={user.email}
              avatar={user.avatar}
            />
          </div>
        ) : (
          <span className="text-sm italic text-muted-foreground">
            System / Unknown
          </span>
        ),
    },
    {
      key: "role",
      label: "Membership",
      sortable: false,
      render: (_, event) => (
        <span className="text-sm">{getMembershipRole(event.type)}</span>
      ),
    },
    {
      key: "newAuditor",
      label: "New Member",
      sortable: false,
      render: (_, event) => {
        const isMembershipEvent =
          event.type.startsWith("auditor_") ||
          event.type.startsWith("expert_") ||
          event.type.startsWith("it_admin_") ||
          event.type.startsWith("specialist_") ||
          event.type.startsWith("framework_specialist_") ||
          event.type.startsWith("org_framework_specialist_");
        if (!isMembershipEvent)
          return <span className="text-sm text-muted-foreground">—</span>;
        if (event.type.endsWith("_unassigned")) {
          return (
            <span className="text-sm text-muted-foreground">Unassigned</span>
          );
        }
        return <AuditorTableCell auditor={getNewMember(event)} />;
      },
    },
    {
      key: "previousMember",
      label: "Previous Member",
      sortable: false,
      render: (_, event) => {
        const previousMember = getPreviousMember(event);
        if (!previousMember) {
          return <span className="text-muted-foreground">—</span>;
        }
        return <AuditorTableCell auditor={previousMember} />;
      },
    },
    {
      key: "reason",
      label: "Reason",
      sortable: false,
      render: (_, event) => (
        <span className="max-w-xs text-sm text-muted-foreground">
          {event.details.reason || "—"}
        </span>
      ),
    },
  ];

  return (
    <Dialog open={true} onOpenChange={onClose}>
      <DialogContent className="flex flex-col overflow-hidden lg:max-w-[90vw]">
        <ModalHeader
          icon="history"
          title="Framework History"
          description="Review assignment changes and subscription terms"
        />

        <Tabs defaultValue="assignment" className="min-h-0 flex-1 p-2">
          <TabsList className="grid w-full grid-cols-3">
            <TabsTrigger value="members">
              Current Members ({assignedMembersCount})
            </TabsTrigger>
            <TabsTrigger value="assignment">
              Assignment History ({history.length})
            </TabsTrigger>
            <TabsTrigger value="subscription">
              Subscription History ({subscriptionHistory.length})
            </TabsTrigger>
          </TabsList>

          <TabsContent value="assignment" className="min-h-0 overflow-hidden">
            {history.length === 0 ? (
              <p className="py-6 text-center text-sm text-muted-foreground">
                No assignment history available
              </p>
            ) : (
              <DataTable
                columns={columns}
                data={history}
                rowKey="id"
                hideToolbar
                hideSearch
                emptyMessage="No assignment history available"
                entityName="Assignment Events"
                className="rounded"
              />
            )}
          </TabsContent>

          <TabsContent value="members" className="min-h-0 overflow-hidden">
            <DataTable
              columns={currentMemberColumns}
              data={currentMembers}
              rowKey="id"
              hideToolbar
              hideSearch
              emptyMessage="No members assigned"
              entityName="Current Members"
              className="rounded"
            />
          </TabsContent>

          <TabsContent value="subscription" className="min-h-0 overflow-hidden">
            {subscriptionHistory.length === 0 ? (
              <p className="py-6 text-center text-sm text-muted-foreground">
                No subscription history available
              </p>
            ) : (
              <DataTable
                columns={subscriptionColumns}
                data={subscriptionHistory}
                rowKey="id"
                hideToolbar
                hideSearch
                emptyMessage="No subscription history available"
                entityName="Subscription Events"
                className="rounded"
              />
            )}
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
}

function getEventPresentation(action) {
  if (action === STATUS_ASSIGNED) {
    return {
      icon: "verified",
      color: "text-green-600 dark:text-green-400",
    };
  }
  if (action === STATUS_REVOKED) {
    return {
      icon: "close-circle",
      color: "text-red-600 dark:text-red-400",
    };
  }
  return {
    icon: "users",
    color: "text-violet-600 dark:text-violet-400",
  };
}

function AuditorTableCell({ auditor }) {
  if (!auditor?.id && !auditor?.name && !auditor?.email) {
    return <span className="text-sm text-muted-foreground">Unassigned</span>;
  }

  return (
    <div className="min-w-48 max-w-64">
      <UserMiniCard
        name={auditor.name || auditor.id || "Unknown auditor"}
        email={auditor.email}
        avatar={auditor.avatar}
      />
    </div>
  );
}
