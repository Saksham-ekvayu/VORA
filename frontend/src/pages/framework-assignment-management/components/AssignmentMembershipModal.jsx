/* eslint-disable react/prop-types */

import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { getAllUsers } from "@/services/userService";
import {
  updateAssignmentAuditor,
  updateAssignmentExpert,
  updateAssignmentItAdmin,
  updateAssignmentOrgFrameworkSpecialist,
} from "@/services/frameworkAssignmentService";
import {
  ROLE_ORG_AUDITOR,
  ROLE_ORG_EXPERT,
  ROLE_ORG_IT_ADMIN,
  ROLE_ORG_FRAMEWORK_SPECIALIST,
} from "@/utils/commonUtils";
import SelectDropdown from "@/components/custom/SelectDropdown";
import UserAvatar from "@/components/custom/UserAvatar";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";

const TAB_DESCRIPTIONS = {
  auditor: "auditor",
  expert: "expert",
  itAdmin: "Primary Org IT Admin",
  specialist: "Org Framework Specialist",
};

function getModalDescription(activeTab, assignment) {
  if (
    activeTab === "expert" &&
    assignment?.finalization?.approvalStatus === "pending_expert_approval"
  ) {
    return "Transfer this pending approval to an active Expert. Existing control work and the current approval stage will be preserved.";
  }
  const roleName = TAB_DESCRIPTIONS[activeTab] || "member";
  return `Choose the ${roleName} responsible for ${assignment?.frameworkName || "this assignment"}.`;
}

function buildMemberOptions(memberList, currentMember) {
  const activeOptions = memberList.map((member) => ({
    value: String(member.id),
    label: `${member.name} (${member.email})`,
    customContent: (
      <div className="flex items-center gap-2.5 py-0.5">
        <UserAvatar
          user={{
            name: member.name,
            email: member.email,
            avatar: member.avatar,
          }}
          className="size-7 text-[10px] rounded shrink-0"
        />
        <div className="flex flex-col min-w-0">
          <span className="text-xs font-semibold text-foreground truncate leading-tight">
            {member.name}
          </span>
          <span className="text-[11px] text-muted-foreground truncate leading-tight">
            {member.email}
          </span>
        </div>
      </div>
    ),
  }));

  const currentId = currentMember?.id ? String(currentMember.id) : "";
  if (
    currentId &&
    !activeOptions.some((option) => option.value === currentId)
  ) {
    activeOptions.unshift({
      value: currentId,
      label: `${currentMember.name || currentId} (${currentMember.email || "Current"})`,
      customContent: (
        <div className="flex items-center gap-2.5 py-0.5">
          <UserAvatar
            user={{
              name: currentMember.name,
              email: currentMember.email,
              avatar: currentMember.avatar,
            }}
            className="size-7 text-[10px] rounded shrink-0"
          />
          <div className="flex flex-col min-w-0">
            <span className="text-xs font-semibold text-foreground truncate leading-tight">
              {currentMember.name || currentId} (Current)
            </span>
            {currentMember.email && (
              <span className="text-[11px] text-muted-foreground truncate leading-tight">
                {currentMember.email}
              </span>
            )}
          </div>
        </div>
      ),
    });
  }
  return activeOptions;
}

function MemberSelectSection({
  label,
  loading,
  search,
  onSearchChange,
  options,
  selectedId,
  onSelectChange,
  memberList,
  roleName,
  disabled,
}) {
  const selectedLabel =
    options.find((option) => option.value === selectedId)?.label ||
    `Select an ${roleName}`;

  let emptyMsg = "";
  if (!loading && memberList.length === 0) {
    emptyMsg = search
      ? `No ${roleName}s found for “${search}”.`
      : `No ${roleName}s found.`;
  }

  return (
    <div className="space-y-1.5">
      <span className="text-sm font-medium">{label}</span>
      <SelectDropdown
        value={loading ? `Loading ${roleName}s...` : selectedLabel}
        options={options}
        onChange={onSelectChange}
        searchInputProps={{
          debounced: true,
          searchTerm: search,
          onSearch: onSearchChange,
          onClearSearch: () => onSearchChange(""),
          loading,
          placeholder: `Search ${roleName} by name or email...`,
        }}
        preserveValueCase
        emptyMessage={emptyMsg}
        disabled={disabled}
        matchTriggerWidth
        className="w-full h-10"
        contentClassName="max-h-60 overflow-y-auto"
        placeholder={`Select an ${roleName}`}
      />
    </div>
  );
}

function ModalTabButtons({ activeTab, onTabSelect }) {
  const tabs = [
    { key: "auditor", label: "Primary Auditor" },
    { key: "expert", label: "Primary Expert" },
    { key: "itAdmin", label: "Primary IT Admin" },
    { key: "specialist", label: "Primary Specialist" },
  ];

  return (
    <div className="flex border-b border-border px-4 pt-2">
      {tabs.map((tab) => {
        const isActive = activeTab === tab.key;
        return (
          <button
            key={tab.key}
            type="button"
            onClick={() => onTabSelect(tab.key)}
            className={`flex-1 border-b-2 py-2 text-center text-sm font-medium transition-colors cursor-pointer ${
              isActive
                ? "border-primary text-primary"
                : "border-transparent text-muted-foreground hover:text-foreground"
            }`}
          >
            {tab.label}
          </button>
        );
      })}
    </div>
  );
}

export default function AssignmentMembershipModal({
  assignment,
  onClose,
  onSuccess,
}) {
  const [activeTab, setActiveTab] = useState("auditor");

  const currentAuditor =
    assignment?.primaryAuditor || assignment?.assignedAuditor;
  const currentExpert = assignment?.primaryExpert;
  const currentItAdmin = assignment?.primaryItAdmin;
  const currentSpecialist = assignment?.primaryOrgFrameworkSpecialist;

  const [auditorList, setAuditorList] = useState([]);
  const [expertList, setExpertList] = useState([]);
  const [itAdminList, setItAdminList] = useState([]);
  const [specialistList, setSpecialistList] = useState([]);
  const [loadingAuditors, setLoadingAuditors] = useState(true);
  const [loadingExperts, setLoadingExperts] = useState(true);
  const [loadingItAdmins, setLoadingItAdmins] = useState(true);
  const [loadingSpecialists, setLoadingSpecialists] = useState(true);

  const [auditorSearch, setAuditorSearch] = useState("");
  const [expertSearch, setExpertSearch] = useState("");
  const [itAdminSearch, setItAdminSearch] = useState("");
  const [specialistSearch, setSpecialistSearch] = useState("");

  const [selectedAuditorId, setSelectedAuditorId] = useState(
    currentAuditor?.id || ""
  );
  const [selectedExpertId, setSelectedExpertId] = useState(
    currentExpert?.id || ""
  );
  const [selectedItAdminId, setSelectedItAdminId] = useState(
    currentItAdmin?.id || ""
  );
  const [selectedSpecialistId, setSelectedSpecialistId] = useState(
    currentSpecialist?.id || ""
  );
  const [auditorReason, setAuditorReason] = useState("");
  const [expertReason, setExpertReason] = useState("");
  const [itAdminReason, setItAdminReason] = useState("");
  const [specialistReason, setSpecialistReason] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setSelectedAuditorId(currentAuditor?.id || "");
    setSelectedExpertId(currentExpert?.id || "");
    setSelectedItAdminId(currentItAdmin?.id || "");
    setSelectedSpecialistId(currentSpecialist?.id || "");
    setAuditorReason("");
    setExpertReason("");
    setItAdminReason("");
    setSpecialistReason("");
  }, [
    assignment?.id,
    currentAuditor?.id,
    currentExpert?.id,
    currentItAdmin?.id,
    currentSpecialist?.id,
  ]);

  useEffect(() => {
    let active = true;
    setLoadingAuditors(true);
    getAllUsers({
      page: 1,
      limit: 50,
      search: auditorSearch,
      role: ROLE_ORG_AUDITOR,
      isActive: "true",
    })
      .then((response) => {
        if (active) setAuditorList(response.data || []);
      })
      .catch((error) => {
        if (active) toast.error(error.message || "Failed to load auditors");
      })
      .finally(() => {
        if (active) setLoadingAuditors(false);
      });
    return () => {
      active = false;
    };
  }, [auditorSearch]);

  useEffect(() => {
    let active = true;
    setLoadingExperts(true);
    getAllUsers({
      page: 1,
      limit: 50,
      search: expertSearch,
      role: ROLE_ORG_EXPERT,
      isActive: "true",
    })
      .then((response) => {
        if (active) setExpertList(response.data || []);
      })
      .catch((error) => {
        if (active) toast.error(error.message || "Failed to load experts");
      })
      .finally(() => {
        if (active) setLoadingExperts(false);
      });
    return () => {
      active = false;
    };
  }, [expertSearch]);

  useEffect(() => {
    let active = true;
    setLoadingItAdmins(true);
    getAllUsers({
      page: 1,
      limit: 50,
      search: itAdminSearch,
      role: ROLE_ORG_IT_ADMIN,
      isActive: "true",
    })
      .then((response) => {
        if (active) setItAdminList(response.data || []);
      })
      .catch((error) => {
        if (active)
          toast.error(error.message || "Failed to load Org IT Admins");
      })
      .finally(() => {
        if (active) setLoadingItAdmins(false);
      });
    return () => {
      active = false;
    };
  }, [itAdminSearch]);

  useEffect(() => {
    let active = true;
    setLoadingSpecialists(true);
    getAllUsers({
      page: 1,
      limit: 50,
      search: specialistSearch,
      role: ROLE_ORG_FRAMEWORK_SPECIALIST,
      isActive: "true",
    })
      .then((response) => {
        if (active) setSpecialistList(response.data || []);
      })
      .catch((error) => {
        if (active) toast.error(error.message || "Failed to load specialists");
      })
      .finally(() => {
        if (active) setLoadingSpecialists(false);
      });
    return () => {
      active = false;
    };
  }, [specialistSearch]);

  const auditorOptions = useMemo(
    () => buildMemberOptions(auditorList, currentAuditor),
    [currentAuditor, auditorList]
  );

  const expertOptions = useMemo(
    () => buildMemberOptions(expertList, currentExpert),
    [currentExpert, expertList]
  );

  const itAdminOptions = useMemo(
    () => buildMemberOptions(itAdminList, currentItAdmin),
    [currentItAdmin, itAdminList]
  );
  const specialistOptions = useMemo(
    () => buildMemberOptions(specialistList, currentSpecialist),
    [currentSpecialist, specialistList]
  );

  const tabConfigs = {
    auditor: {
      label: "Select Auditor",
      roleName: "auditor",
      successLabel: "Primary Auditor",
      actionLabel: "Save Auditor",
      loading: loadingAuditors,
      search: auditorSearch,
      onSearchChange: setAuditorSearch,
      options: auditorOptions,
      selectedId: selectedAuditorId,
      onSelectChange: setSelectedAuditorId,
      memberList: auditorList,
      currentId: currentAuditor?.id ? String(currentAuditor.id) : "",
      reason: auditorReason,
      onReasonChange: setAuditorReason,
      updateFn: updateAssignmentAuditor,
    },
    expert: {
      label: "Select Expert",
      roleName: "expert",
      successLabel: "Primary Expert",
      actionLabel: "Save Expert",
      loading: loadingExperts,
      search: expertSearch,
      onSearchChange: setExpertSearch,
      options: expertOptions,
      selectedId: selectedExpertId,
      onSelectChange: setSelectedExpertId,
      memberList: expertList,
      currentId: currentExpert?.id ? String(currentExpert.id) : "",
      reason: expertReason,
      onReasonChange: setExpertReason,
      updateFn: updateAssignmentExpert,
    },
    itAdmin: {
      label: "Select Org IT Admin",
      roleName: "Org IT Admin",
      successLabel: "Primary Org IT Admin",
      actionLabel: "Save IT Admin",
      loading: loadingItAdmins,
      search: itAdminSearch,
      onSearchChange: setItAdminSearch,
      options: itAdminOptions,
      selectedId: selectedItAdminId,
      onSelectChange: setSelectedItAdminId,
      memberList: itAdminList,
      currentId: currentItAdmin?.id ? String(currentItAdmin.id) : "",
      reason: itAdminReason,
      onReasonChange: setItAdminReason,
      updateFn: updateAssignmentItAdmin,
    },
    specialist: {
      label: "Select Org Framework Specialist",
      roleName: "Org Framework Specialist",
      successLabel: "Primary Org Framework Specialist",
      actionLabel: "Save Specialist",
      loading: loadingSpecialists,
      search: specialistSearch,
      onSearchChange: setSpecialistSearch,
      options: specialistOptions,
      selectedId: selectedSpecialistId,
      onSelectChange: setSelectedSpecialistId,
      memberList: specialistList,
      currentId: currentSpecialist?.id ? String(currentSpecialist.id) : "",
      reason: specialistReason,
      onReasonChange: setSpecialistReason,
      updateFn: updateAssignmentOrgFrameworkSpecialist,
    },
  };

  const currentTab = tabConfigs[activeTab];
  const currentReason = currentTab.reason;
  const currentLoading = currentTab.loading;
  const isCurrentTabChanged =
    Boolean(currentTab.selectedId) &&
    currentTab.selectedId !== currentTab.currentId;

  const handleSave = async () => {
    if (!assignment?.id || !isCurrentTabChanged) return;
    setSaving(true);
    try {
      const response = await currentTab.updateFn(
        assignment.id,
        currentTab.selectedId,
        currentReason.trim() || null
      );

      if (!response?.success) {
        throw new Error(response?.message || `Failed to update ${activeTab}`);
      }

      toast.success(
        response.message || `${currentTab.successLabel} updated successfully`
      );
      await onSuccess?.();
    } catch (error) {
      toast.error(error.message || `Failed to update ${activeTab}`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={Boolean(assignment)} onOpenChange={onClose}>
      <DialogContent className="lg:max-w-2xl">
        <ModalHeader
          icon="users"
          title="Assign Roles"
          description={getModalDescription(activeTab, assignment)}
        />

        <ModalTabButtons activeTab={activeTab} onTabSelect={setActiveTab} />

        <div className="space-y-4 p-4">
          <MemberSelectSection
            label={currentTab.label}
            loading={currentTab.loading}
            search={currentTab.search}
            onSearchChange={currentTab.onSearchChange}
            options={currentTab.options}
            selectedId={currentTab.selectedId}
            onSelectChange={currentTab.onSelectChange}
            memberList={currentTab.memberList}
            roleName={currentTab.roleName}
            disabled={currentTab.loading || saving}
          />

          <Label className="block space-y-1.5">
            <span className="text-sm font-medium">
              Reason for this change{" "}
              <span className="text-xs font-normal text-muted-foreground">
                (Optional)
              </span>
            </span>
            <Textarea
              value={currentReason}
              onChange={(event) =>
                currentTab.onReasonChange(event.target.value)
              }
              maxLength={500}
              rows={3}
              placeholder={`Optionally explain why the ${currentTab.roleName} is being assigned or changed.`}
              className="w-full resize-y rounded border border-input bg-background px-3 py-2 text-sm"
            />
          </Label>
        </div>

        <ModalFooter
          onCancel={onClose}
          onSubmit={handleSave}
          cancelLabel="Cancel"
          actionLabel={currentTab.actionLabel}
          savingLabel="Saving..."
          isSaving={saving}
          isActionDisabled={currentLoading || saving || !isCurrentTabChanged}
        />
      </DialogContent>
    </Dialog>
  );
}
