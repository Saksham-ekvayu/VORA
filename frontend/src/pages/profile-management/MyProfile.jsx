/* eslint-disable react/prop-types */

import { lazy, useState } from "react";
import PageTitle from "@/components/custom/PageTitle";
import { useProfile } from "@/context/profileContext/useProfile";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import Icon from "@/components/custom/icon/Icon";
import { Button } from "@/components/ui/button";
import UserAvatar from "@/components/custom/UserAvatar";
import CustomBadge from "@/components/custom/CustomBadge";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { cn } from "@/lib/utils";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import { isSuperAdmin, isOrgAdmin } from "@/utils/commonUtils";
import { uploadOrganizationAvatarOwn } from "@/services/userService";
import { toast } from "sonner";
import { updateOrganization } from "@/services/organizationService";

const EditProfileModal = lazy(() => import("./components/EditProfileModal"));
const OrganizationManageModal = lazy(
  () =>
    import("@/pages/organizations-management/components/OrganizationManageModal")
);

const renderAddressField = (value) => value || "N/A";

const getManagedByBadgeColor = (type) => (isSuperAdmin(type) ? "red" : "blue");

const renderManagedByCard = (createdBy) => {
  if (
    !createdBy ||
    createdBy === "self" ||
    createdBy.type === "self" ||
    !createdBy.user
  )
    return null;

  return (
    <div className="p-4 rounded border border-border bg-card shadow-xl relative overflow-hidden border-l-4 border-l-primary/80">
      <div className="absolute top-0 right-0 p-4 opacity-5">
        <Icon name="security" size="60px" />
      </div>

      <h4 className="text-[10px] font-bold text-muted-foreground uppercase tracking-[0.2em] mb-4 flex items-center gap-2">
        <span className="w-6 h-px bg-primary/30"></span> Assigned Manager
      </h4>

      <div className="flex items-center gap-3 mb-4">
        <UserAvatar
          user={createdBy.user}
          size="xl"
          className="rounded shadow-lg"
        />
        <div className="flex flex-col gap-1">
          <p className="text-sm font-bold text-foreground leading-tight">
            {createdBy.user.name}
          </p>
          <CustomBadge
            label={createdBy.type}
            color={getManagedByBadgeColor(createdBy.type)}
            className="w-fit"
          />
        </div>
      </div>

      <div className="space-y-2.5 pt-2 border-t border-border/40">
        <div className="flex items-start gap-2.5">
          <Icon
            name="email"
            size="14px"
            className="mt-0.5 text-muted-foreground"
          />
          <span className="text-xs font-medium text-muted-foreground break-all">
            {createdBy.user.email}
          </span>
        </div>
        <div className="flex items-center gap-2.5">
          <Icon name="security" size="14px" className="text-muted-foreground" />
          <span className="text-xs font-bold text-muted-foreground/80 uppercase">
            Primary Authority
          </span>
        </div>
      </div>
    </div>
  );
};

const renderOrganizationBigCard = (
  organization,
  role,
  onRefresh,
  setShowOrganizationEditModal
) => {
  if (!organization) return null;
  const canEdit = isOrgAdmin(role);

  return (
    <div className="p-4 rounded border border-border bg-card shadow-xl relative overflow-hidden border-l-4 border-l-primary/80 space-y-4">
      {/* Background watermark */}
      <div className="absolute top-0 right-0 p-4 opacity-5 pointer-events-none">
        <Icon name="business" size="80px" />
      </div>

      {/* Header */}
      <div className="flex items-center justify-between pb-3 border-b border-border/40 relative z-10">
        <div className="flex items-center gap-2.5">
          <div className="p-1.5 rounded bg-primary/10 text-primary flex items-center justify-center">
            <Icon name="business" size="18px" />
          </div>
          <div>
            <h3 className="text-lg font-bold tracking-tight">Organization</h3>
            <p className="text-xs text-muted-foreground">
              Company details and registered addresses
            </p>
          </div>
        </div>

        {canEdit && (
          <Button
            size="sm"
            variant="outline"
            className="h-8 text-xs px-3 gap-1.5 bg-background/50 hover:bg-background"
            onClick={() => setShowOrganizationEditModal(true)}
          >
            <Icon name="edit" size="14px" />
            Edit Info
          </Button>
        )}
      </div>

      {/* Organization Core Info */}
      <div className="flex items-center gap-4">
        <div className="relative shrink-0">
          <UserAvatar
            user={organization}
            size="3xl"
            editable={canEdit}
            uploadFn={
              canEdit ? (file) => uploadOrganizationAvatarOwn(file) : undefined
            }
            onUploaded={canEdit ? onRefresh : undefined}
            className="rounded shadow-lg"
          />
        </div>
        <div className="flex flex-col gap-1.5 flex-1 min-w-0">
          <h4 className="text-base font-bold text-foreground">
            {organization.name}
          </h4>

          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-sm text-muted-foreground font-medium">
            <span className="flex items-center gap-1.5">
              <Icon
                name="email"
                size="16px"
                className="text-primary/70 shrink-0"
              />
              {organization.email || "N/A"}
            </span>

            {organization.phone && (
              <span className="flex items-center gap-1.5">
                <Icon
                  name="phone"
                  size="14px"
                  className="text-primary/70 shrink-0"
                />
                +{organization.phone}
              </span>
            )}

            {organization.secondaryPhone && (
              <span className="flex items-center gap-1.5">
                <Icon
                  name="phone"
                  size="14px"
                  className="text-primary/70 shrink-0 opacity-70"
                />
                +{organization.secondaryPhone}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Addresses Grid */}
      <div className="grid sm:grid-cols-2 gap-4 pt-2 border-t border-border/40">
        {/* Permanent Address */}
        <div className="p-3 rounded bg-muted/20 border border-border/40 space-y-2">
          <div className="flex items-center gap-2 text-primary font-bold text-xs uppercase tracking-wider">
            <Icon name="home" size="14px" />
            <span>Permanent Address</span>
          </div>
          <div className="space-y-1.5 text-xs">
            <div>
              <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                Locality / Sector
              </span>
              <span className="font-semibold text-foreground wrap-break-words">
                {renderAddressField(
                  organization.address?.permanentAddress?.locality
                )}
              </span>
            </div>
            <div className="grid grid-cols-3 gap-2 pt-1">
              <div>
                <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                  City
                </span>
                <span className="font-semibold text-foreground truncate block">
                  {renderAddressField(
                    organization.address?.permanentAddress?.city
                  )}
                </span>
              </div>
              <div>
                <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                  State
                </span>
                <span className="font-semibold text-foreground truncate block">
                  {renderAddressField(
                    organization.address?.permanentAddress?.state
                  )}
                </span>
              </div>
              <div>
                <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                  Country
                </span>
                <span className="font-semibold text-foreground truncate block">
                  {renderAddressField(
                    organization.address?.permanentAddress?.country
                  )}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Temporary Address */}
        <div className="p-3 rounded bg-muted/20 border border-border/40 space-y-2">
          <div className="flex items-center gap-2 text-primary font-bold text-xs uppercase tracking-wider">
            <Icon name="location" size="14px" />
            <span>Temporary Address</span>
          </div>
          <div className="space-y-1.5 text-xs">
            <div>
              <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                Locality / Sector
              </span>
              <span className="font-semibold text-foreground wrap-break-words">
                {renderAddressField(
                  organization.address?.temporaryAddress?.locality
                )}
              </span>
            </div>
            <div className="grid grid-cols-3 gap-2 pt-1">
              <div>
                <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                  City
                </span>
                <span className="font-semibold text-foreground truncate block">
                  {renderAddressField(
                    organization.address?.temporaryAddress?.city
                  )}
                </span>
              </div>
              <div>
                <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                  State
                </span>
                <span className="font-semibold text-foreground truncate block">
                  {renderAddressField(
                    organization.address?.temporaryAddress?.state
                  )}
                </span>
              </div>
              <div>
                <span className="text-[10px] uppercase font-bold text-muted-foreground tracking-widest block opacity-70">
                  Country
                </span>
                <span className="font-semibold text-foreground truncate block">
                  {renderAddressField(
                    organization.address?.temporaryAddress?.country
                  )}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

const renderTimelineCard = (profileData) => (
  <div className="p-4 rounded border border-border bg-card shadow-xl overflow-hidden relative group border-l-4 border-l-primary/80">
    <div className="absolute top-0 right-0 w-32 h-32 bg-primary/5 rounded blur-3xl -translate-y-1/2 translate-x-1/2 pointer-events-none"></div>

    <div className="flex items-center gap-2.5 mb-4">
      <div className="p-1.5 rounded bg-primary/10 text-primary flex items-center justify-center">
        <Icon name="clock" size="18px" />
      </div>
      <h3 className="text-lg font-bold tracking-tight">Timeline & Activity</h3>
    </div>

    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 relative z-10">
      <div className="p-4 rounded bg-muted/20 border border-border/40 hover:bg-muted/30">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded bg-green-500/10 text-green-600 flex items-center justify-center">
            <Icon name="calendar" size="16px" />
          </div>
          <div className="flex flex-col">
            <span className="text-[10px] uppercase font-semibold text-muted-foreground tracking-tighter">
              Registration Date
            </span>
            <span className="text-xs font-semibold">
              {formatDateWithMonthNameAndTime(profileData.createdAt, true)}
            </span>
          </div>
        </div>
      </div>

      <div className="p-4 rounded bg-muted/20 border border-border/40 hover:bg-muted/30">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded bg-orange-500/10 text-orange-600 flex items-center justify-center">
            <Icon name="refresh" size="16px" />
          </div>
          <div className="flex flex-col">
            <span className="text-[10px] uppercase font-semibold text-muted-foreground tracking-tighter">
              Last Profile Sync
            </span>
            <span className="text-xs font-semibold">
              {formatDateWithMonthNameAndTime(profileData.updatedAt, true)}
            </span>
          </div>
        </div>
      </div>
    </div>
  </div>
);

const renderSecurityProfileCard = (isEmailVerified) => (
  <div className="p-4 rounded border border-border bg-linear-to-br from-card to-muted/20 shadow-xl border-l-4 border-l-primary/80">
    <h4 className="text-[10px] font-bold text-muted-foreground uppercase tracking-[0.2em] mb-3">
      Security Profile
    </h4>

    <div className="space-y-2">
      <div className="flex items-center justify-between p-2 rounded bg-card border border-border/40">
        <div className="flex items-center gap-2.5">
          <div
            className={cn(
              "w-7 h-7 rounded flex items-center justify-center",
              isEmailVerified
                ? "bg-green-500/10 text-green-600"
                : "bg-red-500/10 text-red-600"
            )}
          >
            <Icon name={isEmailVerified ? "check" : "close"} size="14px" />
          </div>
          <span className="text-xs font-bold">Email Status</span>
        </div>
        <span
          className={cn(
            "text-[10px] font-black uppercase tracking-widest",
            isEmailVerified ? "text-green-600" : "text-red-500"
          )}
        >
          {isEmailVerified ? "Verified" : "Action Req"}
        </span>
      </div>
    </div>

    <p className="mt-3 text-[10px] text-muted-foreground leading-relaxed italic text-center opacity-80">
      Your security credentials are systematically enforced by the central
      authority.
    </p>
  </div>
);

function MyProfile() {
  const {
    profile: profileData,
    loading,
    error,
    fetchProfile: fetchProfileData,
  } = useProfile();
  const [showEditModal, setShowEditModal] = useState(false);
  const [showOrganizationEditModal, setShowOrganizationEditModal] =
    useState(false);

  const handleUpdateOrganization = async (data) => {
    try {
      const orgId =
        profileData.organization?.id || profileData.organization?._id;
      const response = await updateOrganization(orgId, data);
      if (!response?.success) {
        throw new Error(response?.message || "Failed to update organization");
      }
      toast.success(response.message || "Organization updated successfully");
      fetchProfileData();
    } catch (e) {
      console.error("Update organization error:", e);
      throw e;
    }
  };

  if (loading) {
    return <LoadingSpinner className={"min-h-[calc(100vh-100px)]"} />;
  }

  if (error || !profileData) {
    return (
      <div className="flex items-center justify-center min-h-[calc(100vh-180px)]">
        <div className="text-center p-8 rounded border border-border bg-card max-w-md w-full">
          <div className="w-16 h-16 bg-red-500/10 rounded flex items-center justify-center mx-auto mb-4">
            <Icon name="error" size="36px" className="text-red-500" />
          </div>
          <p className="text-base font-medium text-destructive mb-6">
            {error || "We couldn't retrieve your profile information."}
          </p>
          <div className="flex justify-center">
            <Button
              onClick={fetchProfileData}
              variant="outline"
              className="px-8 gap-2"
            >
              <Icon name="refresh" size="16px" /> Retry
            </Button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-2 my-2">
      <PageTitle title="My Profile" />
      {/* Premium Profile Header Card */}
      <div className="relative group">
        <div className="absolute -inset-1 bg-linear-to-r from-primary/30 to-primary-2/30 rounded blur-xl opacity-25 group-hover:opacity-40 transition"></div>
        <div className="relative rounded border border-border bg-card shadow-xl overflow-hidden">
          {/* Cover Art with Glassmorphism Overlay */}
          <div className="h-24 bg-linear-to-r from-primary to-primary-2 relative overflow-hidden">
            {/* Abstract design elements */}
            <div className="absolute top-0 right-0 w-64 h-64 bg-white/10 rounded -translate-y-1/2 translate-x-1/2 blur-3xl"></div>
            <div className="absolute bottom-0 left-0 w-48 h-48 bg-black/10 rounded translate-y-1/2 -translate-x-1/2 blur-2xl"></div>

            <div className="absolute inset-0 bg-linear-to-b from-transparent to-black/30"></div>

            {/* Action Buttons on Header */}
            <div className="absolute top-4 right-4 flex gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => setShowEditModal(true)}
              >
                <Icon name="edit" size="16px" className="mr-2" />
                Update Profile
              </Button>
            </div>
          </div>

          {/* Profile Core Info Row */}
          <div className="px-4 pb-4">
            <div className="relative flex flex-col md:flex-row md:items-end gap-4 -mt-10">
              {/* Avatar with status ring */}
              <div className="relative p-1.5 bg-card rounded shadow-xl border border-border/50">
                <UserAvatar
                  user={profileData}
                  size="4xl"
                  className="rounded text-3xl"
                  editable
                  onUploaded={fetchProfileData}
                />
              </div>

              <div className="flex-1 pb-1">
                <div className="flex flex-wrap items-center gap-2 mb-1.5">
                  <h1 className="text-2xl font-extrabold text-foreground tracking-tight">
                    {profileData.name}
                  </h1>
                  <CustomBadge
                    role={profileData.role}
                    size="sm"
                    className="uppercase tracking-widest"
                  />
                </div>

                <div className="flex flex-wrap gap-y-1.5 gap-x-4 text-sm">
                  <span className="flex items-center gap-2 text-muted-foreground font-medium">
                    <Icon
                      name="email"
                      size="14px"
                      className="text-primary/70"
                    />
                    {profileData.email}
                  </span>
                  <span className="flex items-center gap-2 text-muted-foreground font-medium">
                    <Icon
                      name="phone"
                      size="14px"
                      className="text-primary/70"
                    />
                    +{profileData.phone}
                  </span>
                  <span className="flex items-center gap-2 text-muted-foreground font-medium">
                    <Icon
                      name="calendar"
                      size="14px"
                      className="text-primary/70"
                    />
                    Joined{" "}
                    {formatDateWithMonthNameAndTime(
                      profileData.createdAt,
                      "MMM YYYY"
                    )}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Profile Detail Grid */}
      <div className="grid lg:grid-cols-3 gap-2">
        {/* Main Info Columns */}
        <div className="lg:col-span-2 space-y-2">
          {/* Bio/Summary (If application has one) or Identity Section */}
          <div className="p-4 rounded border border-border bg-card shadow-xl border-l-4 border-l-primary/80">
            <div className="flex items-center gap-2.5 mb-4">
              <div className="p-1.5 rounded bg-primary/10 text-primary flex items-center justify-center">
                <Icon name="user" size="18px" />
              </div>
              <h3 className="text-lg font-bold tracking-tight">
                Personal Identity
              </h3>
            </div>

            <div className="grid sm:grid-cols-12 gap-x-2 gap-y-4">
              <div className="group col-span-3">
                <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest mb-1 opacity-60">
                  Display Name
                </p>
                <p className="text-base font-semibold text-foreground border-b border-transparent group-hover:border-primary/20 py-1">
                  {profileData.name}
                </p>
              </div>
              <div className="group col-span-4">
                <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest mb-1 opacity-60">
                  Primary Email
                </p>
                <p className="text-base font-semibold text-foreground border-b border-transparent group-hover:border-primary/20 py-1 truncate">
                  {profileData.email}
                </p>
              </div>

              <div className="group col-span-2">
                <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest mb-1 opacity-60">
                  Phone Number
                </p>
                <p className="text-base font-semibold text-foreground border-b border-transparent group-hover:border-primary/20 py-1">
                  {renderAddressField(
                    profileData.phone ? `+${profileData.phone}` : ""
                  )}
                </p>
              </div>
              <div className="group col-span-3">
                <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest mb-1 opacity-60">
                  Secondary Phone Number
                </p>

                <p className="text-base font-semibold text-foreground border-b border-transparent group-hover:border-primary/20 py-1">
                  {renderAddressField(
                    profileData.secondaryPhone
                      ? `+${profileData.secondaryPhone}`
                      : ""
                  )}
                </p>
              </div>
              <div className="group col-span-3">
                <div className="group">
                  <p className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest mb-1 opacity-60"></p>
                </div>
              </div>
            </div>
          </div>

          {/* Big Organization Profile Card on Left */}
          {profileData.organization &&
            renderOrganizationBigCard(
              profileData.organization,
              profileData.role,
              fetchProfileData,
              setShowOrganizationEditModal
            )}

          {/* If user has no organization (e.g. Superadmin), render timeline on left */}
          {!profileData.organization && renderTimelineCard(profileData)}
        </div>

        {/* Sidebar Info */}
        <div className="space-y-2">
          {/* Managed By Card */}
          {renderManagedByCard(profileData.createdBy)}

          {/* Security Status Card */}
          {renderSecurityProfileCard(profileData.isEmailVerified)}

          {/* If organization exists, render timeline in sidebar */}
          {profileData.organization && renderTimelineCard(profileData)}
        </div>
      </div>

      {/* Modals */}
      {showEditModal && (
        <LazyBoundary fallback={null}>
          <EditProfileModal
            isOpen={showEditModal}
            onClose={() => setShowEditModal(false)}
            profileData={profileData}
            onUpdate={fetchProfileData}
          />
        </LazyBoundary>
      )}

      {showOrganizationEditModal && profileData?.organization && (
        <LazyBoundary fallback={null}>
          <OrganizationManageModal
            open={showOrganizationEditModal}
            onOpenChange={setShowOrganizationEditModal}
            mode="update"
            organization={profileData.organization}
            onSave={handleUpdateOrganization}
          />
        </LazyBoundary>
      )}
    </div>
  );
}

export default MyProfile;
