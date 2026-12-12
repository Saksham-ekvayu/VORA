/* eslint-disable react/prop-types */

import { useEffect, useState } from "react";
import Icon from "@/components/custom/icon/Icon";
import PhoneInputField from "@/components/custom/PhoneInputField";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { cn } from "@/lib/utils";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import AddressFields from "@/components/custom/AddressFields";
import { Country, State } from "country-state-city";
import { useModalState } from "@/hooks/useModalState";
import { useErrorHandler } from "@/hooks/useErrorHandler";
import { validateOrganizationManageForm } from "@/utils/formValidation";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";

const EMPTY_FORM_DATA = {
  name: "",
  email: "",
  phone: "",
  secondaryPhone: "",
  permanentCountry: "",
  permanentState: "",
  permanentCity: "",
  permanentLocality: "",
  temporaryCountry: "",
  temporaryState: "",
  temporaryCity: "",
  temporaryLocality: "",
};

// Helper to check if addresses are identical
const areAddressesSame = (addr1, addr2) => {
  if (!addr1 || !addr2) return false;
  return (
    Boolean(addr1.country) &&
    (addr1.country || "") === (addr2.country || "") &&
    (addr1.state || "") === (addr2.state || "") &&
    (addr1.city || "") === (addr2.city || "") &&
    (addr1.locality || "") === (addr2.locality || "")
  );
};

// Helper to find country and state codes from names
const findGeographicCodes = (countryName, stateName) => {
  if (!countryName) return { countryCode: "", stateCode: "" };

  const country = Country.getAllCountries().find((c) => c.name === countryName);
  if (!country) return { countryCode: "", stateCode: "" };

  let stateCode = "";
  if (stateName) {
    const state = State.getStatesOfCountry(country.isoCode).find(
      (s) => s.name === stateName
    );
    if (state) stateCode = state.isoCode;
  }

  return { countryCode: country.isoCode, stateCode };
};

const formatPhone = (phone) => {
  if (!phone) return "";
  return phone.startsWith("+") ? phone : `+${phone}`;
};

const getInitialModalState = (organization, mode) => {
  if (mode !== "update" || !organization) {
    return {
      formData: { ...EMPTY_FORM_DATA },
      isSame: false,
      permanentCodes: { countryCode: "", stateCode: "" },
      temporaryCodes: { countryCode: "", stateCode: "" },
    };
  }

  const permanentAddr = organization.address?.permanentAddress || {};
  const temporaryAddr = organization.address?.temporaryAddress || {};
  const isSame = areAddressesSame(permanentAddr, temporaryAddr);
  const activeTemp = isSame ? permanentAddr : temporaryAddr;

  return {
    formData: {
      name: organization.name || "",
      email: organization.email || "",
      phone: formatPhone(organization.phone),
      secondaryPhone: formatPhone(organization.secondaryPhone),
      permanentCountry: permanentAddr.country || "",
      permanentState: permanentAddr.state || "",
      permanentCity: permanentAddr.city || "",
      permanentLocality: permanentAddr.locality || "",
      temporaryCountry: activeTemp.country || "",
      temporaryState: activeTemp.state || "",
      temporaryCity: activeTemp.city || "",
      temporaryLocality: activeTemp.locality || "",
    },
    isSame,
    permanentCodes: findGeographicCodes(
      permanentAddr.country,
      permanentAddr.state
    ),
    temporaryCodes: findGeographicCodes(activeTemp.country, activeTemp.state),
  };
};

const buildOrganizationPayload = (formData, isSameAddress) => {
  const permanentAddress = {
    country: formData.permanentCountry,
    state: formData.permanentState,
    city: formData.permanentCity,
    locality: formData.permanentLocality,
  };

  const temporaryAddress = isSameAddress
    ? { ...permanentAddress }
    : {
        country: formData.temporaryCountry,
        state: formData.temporaryState,
        city: formData.temporaryCity,
        locality: formData.temporaryLocality,
      };

  return {
    name: formData.name,
    email: formData.email,
    phone: formData.phone ? formData.phone.replace(/^\+/, "") : "",
    secondaryPhone: formData.secondaryPhone
      ? formData.secondaryPhone.replace(/^\+/, "")
      : "",
    address: {
      permanentAddress,
      temporaryAddress,
    },
  };
};

const syncAddressField = (prev, isSame, updates) => {
  if (!isSame) return { ...prev, ...updates };

  const tempUpdates = {};
  if ("permanentCountry" in updates)
    tempUpdates.temporaryCountry = updates.permanentCountry;
  if ("permanentState" in updates)
    tempUpdates.temporaryState = updates.permanentState;
  if ("permanentCity" in updates)
    tempUpdates.temporaryCity = updates.permanentCity;
  if ("permanentLocality" in updates)
    tempUpdates.temporaryLocality = updates.permanentLocality;

  return { ...prev, ...updates, ...tempUpdates };
};

const getModalMeta = (mode) => {
  const isCreate = mode === "create";
  return {
    title: isCreate ? "Create New Organization" : "Update Organization",
    icon: isCreate ? "plus" : "edit",
    description: isCreate
      ? "Fill in the form below to create a new organization organization"
      : "Update the organization organization details in the form below",
    actionLabel: isCreate ? "Create Organization" : "Save Changes",
  };
};

function OrganizationBasicsFields({ formData, handleChange, errors, mode }) {
  return (
    <div className="space-y-2">
      <div className="bg-card shadow-xs border border-border flex flex-col gap-5 p-5 rounded">
        <h3 className="text-sm font-bold flex items-center gap-2 text-primary border-b pb-2">
          <Icon name="building" size="16px" /> Organization Details
        </h3>
        <div className="grid grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <Label htmlFor="organization-name">
              Organization Name <span className="required">*</span>
            </Label>
            <Input
              id="organization-name"
              type="text"
              leftIcon="building-2"
              className={
                errors.name && "border-red-500 focus-visible:ring-red-500/20"
              }
              value={formData.name}
              onChange={(e) => handleChange("name", e.target.value)}
              placeholder="Enter organization name"
              required
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="organization-email">
              Contact Email <span className="required">*</span>
            </Label>
            <Input
              id="organization-email"
              type="email"
              leftIcon="mail"
              className={cn(
                errors.email && "border-red-500 focus-visible:ring-red-500/20",
                mode === "update" && "bg-muted/50 opacity-60 cursor-not-allowed"
              )}
              value={formData.email}
              onChange={(e) => handleChange("email", e.target.value)}
              placeholder="Enter contact email"
              disabled={mode === "update"}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="organization-phone" className="text-sm font-medium">
              Phone Number
            </Label>
            <PhoneInputField
              id="organization-phone"
              value={formData.phone}
              onChange={(val) => handleChange("phone", val)}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="organization-secondary-phone">
              Secondary Phone Number
            </Label>
            <PhoneInputField
              id="organization-secondary-phone"
              value={formData.secondaryPhone}
              onChange={(val) => handleChange("secondaryPhone", val)}
            />
          </div>
        </div>
      </div>
    </div>
  );
}

function PermanentAddressSection({
  formData,
  codes,
  onCountrySelect,
  onStateSelect,
  onCitySelect,
  onLocalityChange,
}) {
  return (
    <div className="bg-card shadow-xs border border-border flex flex-col gap-4 p-4 rounded">
      <h3 className="text-sm font-bold flex items-center gap-2 text-primary border-b pb-2">
        <Icon name="location" size="16px" /> Permanent Address
      </h3>

      <AddressFields
        prefix="permanent"
        countryValue={formData.permanentCountry}
        stateValue={formData.permanentState}
        cityValue={formData.permanentCity}
        localityValue={formData.permanentLocality}
        countryCode={codes.countryCode}
        stateCode={codes.stateCode}
        onCountrySelect={onCountrySelect}
        onStateSelect={onStateSelect}
        onCitySelect={onCitySelect}
        onLocalityChange={onLocalityChange}
      />
    </div>
  );
}

function TemporaryAddressSection({
  formData,
  codes,
  isSameAddress,
  onSameAddressChange,
  onCountrySelect,
  onStateSelect,
  onCitySelect,
  onLocalityChange,
}) {
  return (
    <div className="bg-card shadow-xs border border-border flex flex-col gap-4 p-4 rounded">
      <div className="flex items-center justify-between border-b pb-2">
        <h3 className="text-sm font-bold flex items-center gap-2 text-primary">
          <Icon name="location" size="16px" /> Temporary Address
        </h3>
        <div className="flex items-center space-x-2">
          <Checkbox
            id="org-same-address"
            checked={isSameAddress}
            onCheckedChange={onSameAddressChange}
          />
          <label
            htmlFor="org-same-address"
            className="text-xs font-medium cursor-pointer leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
          >
            Same as Permanent Address
          </label>
        </div>
      </div>

      {!isSameAddress && (
        <AddressFields
          prefix="temporary"
          countryValue={formData.temporaryCountry}
          stateValue={formData.temporaryState}
          cityValue={formData.temporaryCity}
          localityValue={formData.temporaryLocality}
          countryCode={codes.countryCode}
          stateCode={codes.stateCode}
          onCountrySelect={onCountrySelect}
          onStateSelect={onStateSelect}
          onCitySelect={onCitySelect}
          onLocalityChange={onLocalityChange}
        />
      )}
    </div>
  );
}

export default function OrganizationManageModal({
  open,
  onOpenChange,
  mode = "create",
  organization = null,
  onSave,
}) {
  const { handleError, handleValidationError } = useErrorHandler();
  const modalState = useModalState(mode);
  const [formData, setFormData] = useState({ ...EMPTY_FORM_DATA });

  const [permanentCountryCode, setPermanentCountryCode] = useState("");
  const [permanentStateCode, setPermanentStateCode] = useState("");
  const [temporaryCountryCode, setTemporaryCountryCode] = useState("");
  const [temporaryStateCode, setTemporaryStateCode] = useState("");
  const [isSameAddress, setIsSameAddress] = useState(false);

  useEffect(() => {
    const initial = getInitialModalState(organization, mode);
    setFormData(initial.formData);
    setIsSameAddress(initial.isSame);
    setPermanentCountryCode(initial.permanentCodes.countryCode);
    setPermanentStateCode(initial.permanentCodes.stateCode);
    setTemporaryCountryCode(initial.temporaryCodes.countryCode);
    setTemporaryStateCode(initial.temporaryCodes.stateCode);
  }, [organization, mode]);

  const handleChange = (field, value) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
    modalState.setErrors((prev) => ({ ...prev, [field]: null }));
  };

  const handleSameAddressChange = (checked) => {
    setIsSameAddress(checked);
    if (checked) {
      setFormData((prev) => ({
        ...prev,
        temporaryCountry: prev.permanentCountry,
        temporaryState: prev.permanentState,
        temporaryCity: prev.permanentCity,
        temporaryLocality: prev.permanentLocality,
      }));
      setTemporaryCountryCode(permanentCountryCode);
      setTemporaryStateCode(permanentStateCode);
      modalState.setErrors((prev) => ({
        ...prev,
        temporaryCountry: null,
        temporaryState: null,
        temporaryCity: null,
        temporaryLocality: null,
      }));
    }
  };

  const handlePermanentCountrySelect = (item) => {
    setPermanentCountryCode(item.code);
    setPermanentStateCode("");
    if (isSameAddress) {
      setTemporaryCountryCode(item.code);
      setTemporaryStateCode("");
    }
    setFormData((prev) =>
      syncAddressField(prev, isSameAddress, {
        permanentCountry: item.value,
        permanentState: "",
        permanentCity: "",
      })
    );
  };

  const handlePermanentStateSelect = (item) => {
    setPermanentStateCode(item.code);
    if (isSameAddress) {
      setTemporaryStateCode(item.code);
    }
    setFormData((prev) =>
      syncAddressField(prev, isSameAddress, {
        permanentState: item.value,
        permanentCity: "",
      })
    );
  };

  const handlePermanentCitySelect = (item) => {
    setFormData((prev) =>
      syncAddressField(prev, isSameAddress, {
        permanentCity: item.value,
      })
    );
  };

  const handlePermanentLocalityChange = (value) => {
    setFormData((prev) =>
      syncAddressField(prev, isSameAddress, {
        permanentLocality: value,
      })
    );
  };

  const handleTemporaryCountrySelect = (item) => {
    setTemporaryCountryCode(item.code);
    setTemporaryStateCode("");
    setFormData((prev) => ({
      ...prev,
      temporaryCountry: item.value,
      temporaryState: "",
      temporaryCity: "",
    }));
  };

  const handleTemporaryStateSelect = (item) => {
    setTemporaryStateCode(item.code);
    setFormData((prev) => ({
      ...prev,
      temporaryState: item.value,
      temporaryCity: "",
    }));
  };

  const handleTemporaryCitySelect = (item) => {
    setFormData((prev) => ({ ...prev, temporaryCity: item.value }));
  };

  const handleTemporaryLocalityChange = (value) => {
    setFormData((prev) => ({ ...prev, temporaryLocality: value }));
  };

  const validateForm = () => {
    const newErrors = validateOrganizationManageForm(formData, isSameAddress);
    modalState.setErrors(newErrors);
    return handleValidationError(newErrors);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validateForm()) return;

    modalState.setLoading(true);
    try {
      const payload = buildOrganizationPayload(formData, isSameAddress);
      await onSave(payload);
      onOpenChange(false);
    } catch (error) {
      handleError(error, "Error saving organization");
    } finally {
      modalState.setLoading(false);
    }
  };

  const meta = getModalMeta(mode);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[60vw]">
        <ModalHeader
          icon={meta.icon}
          title={meta.title}
          description={meta.description}
        />
        <form onSubmit={handleSubmit}>
          <div className="grid grid-cols-1 gap-2 p-2 overflow-y-auto max-h-[75vh] bg-slate-50/40 dark:bg-slate-900/40">
            <OrganizationBasicsFields
              formData={formData}
              handleChange={handleChange}
              errors={modalState.errors}
              mode={mode}
            />

            <div className="space-y-3">
              <PermanentAddressSection
                formData={formData}
                codes={{
                  countryCode: permanentCountryCode,
                  stateCode: permanentStateCode,
                }}
                onCountrySelect={handlePermanentCountrySelect}
                onStateSelect={handlePermanentStateSelect}
                onCitySelect={handlePermanentCitySelect}
                onLocalityChange={handlePermanentLocalityChange}
              />

              <TemporaryAddressSection
                formData={formData}
                codes={{
                  countryCode: temporaryCountryCode,
                  stateCode: temporaryStateCode,
                }}
                isSameAddress={isSameAddress}
                onSameAddressChange={handleSameAddressChange}
                onCountrySelect={handleTemporaryCountrySelect}
                onStateSelect={handleTemporaryStateSelect}
                onCitySelect={handleTemporaryCitySelect}
                onLocalityChange={handleTemporaryLocalityChange}
              />
            </div>
          </div>

          <ModalFooter
            onCancel={() => onOpenChange(false)}
            isSaving={modalState.loading}
            actionLabel={meta.actionLabel}
          />
        </form>
      </DialogContent>
    </Dialog>
  );
}
