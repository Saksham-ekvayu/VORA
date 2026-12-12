import { isValidPhoneNumber } from "react-phone-number-input";
import {
  ROLE_ORG_ADMIN,
  ROLE_ORG_AUDITOR,
  ROLE_ORG_EXPERT,
  ROLE_ORG_IT_ADMIN,
  ROLE_ORG_FRAMEWORK_SPECIALIST,
} from "./commonUtils.js";

/**
 * Shared validation rules for frontend forms and controls.
 */

export const ALLOWED_FRAMEWORK_FILE_TYPES = [
  "application/pdf",
  "application/msword",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
];

export const generateFrameworkVersionPrefix = (categoryCode) =>
  categoryCode?.trim() ? `${categoryCode.trim().toUpperCase()}:` : "";

export const validateFrameworkVersion = (version, categoryCode) => {
  if (!version?.trim()) {
    return { isValid: false, message: "Framework version is required" };
  }

  const expectedPrefix = generateFrameworkVersionPrefix(categoryCode);

  if (expectedPrefix && !version.startsWith(expectedPrefix)) {
    return {
      isValid: false,
      message: `Version should start with "${expectedPrefix}"`,
    };
  }

  const versionContent = version.replace(expectedPrefix, "").trim();
  if (!versionContent) {
    return {
      isValid: false,
      message: "Please add year after the prefix (e.g., 2022, 2023)",
    };
  }

  if (!/\b(19|20|21)\d{2}\b/.test(versionContent)) {
    return {
      isValid: false,
      message: "Version must contain a valid year (e.g., 2020, 2022, 2023)",
    };
  }

  return { isValid: true, message: "" };
};

export const validateFrameworkFile = (file, handleError) => {
  if (!file) return false;

  if (!ALLOWED_FRAMEWORK_FILE_TYPES.includes(file.type)) {
    handleError(
      new Error("File type not supported"),
      "File type not supported. Please upload PDF, DOC, DOCX files."
    );
    return false;
  }

  if (file.size > 50 * 1024 * 1024) {
    handleError(
      new Error("File size exceeded"),
      "File size must be less than 50MB"
    );
    return false;
  }

  return true;
};

export const validateDeploymentDocumentFile = (file, toast) => {
  if (!file) return false;

  if (!ALLOWED_FRAMEWORK_FILE_TYPES.includes(file.type)) {
    toast.error(
      "File type not supported. Please upload PDF, DOC, or DOCX files."
    );
    return false;
  }

  if (file.size > 50 * 1024 * 1024) {
    toast.error("File size must be less than 50MB");
    return false;
  }

  return true;
};

export const validateDeploymentFrameworkFile = (file, toast) => {
  if (!file) return false;

  if (!ALLOWED_FRAMEWORK_FILE_TYPES.includes(file.type)) {
    toast.error(
      `File type not supported for ${file.name}. Please upload PDF, DOC, or DOCX files.`
    );
    return false;
  }

  if (file.size > 50 * 1024 * 1024) {
    toast.error(`File size must be less than 50MB for ${file.name}`);
    return false;
  }

  return true;
};

export const validateDateRange = (startDate, endDate, today) => {
  if (!startDate && !endDate) return null;
  if (startDate && !endDate) return "Please select an end date.";
  if (!startDate && endDate) return "Please select a start date.";
  if (startDate > today) return "Start date cannot be in the future.";
  if (endDate > today) return "End date cannot be in the future.";
  if (startDate > endDate) return "End date must be after start date.";
  return null;
};

export const validateRequiredValue = (value, label) => {
  if (
    value == null ||
    value === "" ||
    (typeof value === "string" && !value.trim())
  ) {
    return `${label} is required`;
  }
  return null;
};

export const validateTextInput = (value, label) => {
  if (typeof value !== "string" || !value) return null;
  return /([a-z])\1{2,}/iu.test(value)
    ? `${label} cannot contain the same letter more than twice in a row`
    : null;
};

export const validateDesignation = (value) => {
  if (typeof value !== "string" || !value.trim()) return null;
  const trimmed = value.trim();
  const repeatedError = validateTextInput(trimmed, "Designation");
  if (repeatedError) return repeatedError;
  if (!/^[a-zA-Z0-9\s\-()_]+$/.test(trimmed)) {
    return "Designation can only contain letters, numbers, spaces, hyphens (-), underscores (_), and parentheses (()).";
  }
  if (trimmed.replace(/\s+/g, "").length > 15) {
    return "Designation must not exceed 15 characters (excluding spaces)";
  }
  return null;
};

export const validateCategoryForm = (formData) => {
  const errors = {};
  const codeError = validateRequiredValue(formData.code, "Code");
  if (codeError) errors.code = codeError;

  const nameError =
    validateRequiredValue(
      formData.frameworkCategoryName,
      "Framework category name"
    ) ||
    validateTextInput(
      formData.frameworkCategoryName,
      "Framework category name"
    );
  if (nameError) errors.frameworkCategoryName = nameError;

  const descriptionError = validateTextInput(
    formData.description,
    "Description"
  );
  if (descriptionError) errors.description = descriptionError;

  return errors;
};

export const validateEvidencePath = (path, source = "local") => {
  if (!path?.trim()) {
    return "Path is required";
  }

  const trimmed = path.trim();
  const normalizedSource = (source || "local").toLowerCase();

  if (normalizedSource === "aws") {
    const isS3Uri =
      /^s3[an]?:\/\/[a-z0-9][a-z0-9.-]{1,61}[a-z0-9](\/.*)?$/i.test(trimmed);
    const isBucketPath = /^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9](\/.*)?$/i.test(
      trimmed
    );
    const isS3Url = /^https?:\/\/[^\s/$.?#].[^\s]*$/i.test(trimmed);
    if (!isS3Uri && !isBucketPath && !isS3Url) {
      return "Please enter a valid AWS S3 path (e.g. s3://bucket-name/folder)";
    }
    return null;
  }

  const isWindowsDrive = /^[a-zA-Z]:[/\\]/.test(trimmed);
  const isUnc = /^(\\\\|\/\/)[^/\\:*?"<>|]+[/\\]/.test(trimmed);
  const isUnixAbs = /^\/[^:*?"<>|]*/.test(trimmed);
  const isHomeDir = /^~[/\\][^:*?"<>|]*/.test(trimmed);
  const isRelativeWithSlash = /^(\.\.?[/\\]|[a-zA-Z0-9_-]+[/\\]).+/.test(
    trimmed
  );
  const isRemoteServer =
    /^(ssh|sftp):\/\/[^/\\:*?"<>|\s]+\/.+$/i.test(trimmed) ||
    /^([a-zA-Z0-9._-]+@)?[a-zA-Z0-9._-]{2,}:\/[^*?"<>|]*$/.test(trimmed);

  const restToCheck = isWindowsDrive ? trimmed.slice(2) : trimmed;
  const hasIllegalChars = /[*?"<>|]/.test(restToCheck);

  if (
    hasIllegalChars ||
    (!isWindowsDrive &&
      !isUnc &&
      !isUnixAbs &&
      !isHomeDir &&
      !isRelativeWithSlash &&
      !isRemoteServer)
  ) {
    return String.raw`Please enter a valid directory path (e.g. C:\Users\..., /home/..., or user@host:/path/...)`;
  }

  return null;
};

export const validateEvidencePathSourceForm = (path, source) => ({
  path:
    validateRequiredValue(path, "Path") ||
    validateTextInput(path, "Path") ||
    validateEvidencePath(path, source),
  source:
    validateRequiredValue(source, "Source") ||
    validateTextInput(source, "Source"),
});

export const validateControlForm = ({
  type,
  sectionId,
  newSection,
  name,
  description,
  points,
}) =>
  (type === "add" && sectionId === "other"
    ? validateTextInput(newSection, "Section name")
    : null) ||
  validateTextInput(name, "Control name") ||
  validateTextInput(description, "Control description") ||
  (points || []).reduce(
    (error, point) =>
      error || validateTextInput(point.name, "Deployment point"),
    null
  );

export const validateSectionName = (name) =>
  validateTextInput(name, "Section name");

export const validateReviewerRemark = (remark) =>
  validateTextInput(remark, "Remark");

export const validateReviewComments = (comments) =>
  validateTextInput(comments, "Comments");

export const validateRequiredReviewComments = (comments) =>
  validateRequiredValue(comments, "Review comments");

export const validateRejectionReason = (reason) =>
  validateTextInput(reason, "Rejection reason");

export const PASSWORD_STRENGTH_RULES = [
  { label: "At least 8 characters", test: (value) => value.length >= 8 },
  { label: "One uppercase letter", test: (value) => /[A-Z]/.test(value) },
  { label: "One lowercase letter", test: (value) => /[a-z]/.test(value) },
  { label: "One number", test: (value) => /\d/.test(value) },
  {
    label: "One special character (@$!%*#?&)",
    test: (value) => /[@$!%*#?&]/.test(value),
  },
];

export const validatePasswordStrength = (password) => {
  const isValid =
    typeof password === "string" &&
    PASSWORD_STRENGTH_RULES.every((rule) => rule.test(password));

  return isValid ? null : "Password does not meet security requirements";
};

export const validatePasswordConfirmation = (password, confirmation) =>
  password === confirmation ? null : "Passwords do not match";

export const validateOtp = (otp) =>
  typeof otp === "string" && /^\d{6}$/.test(otp)
    ? null
    : "Please enter a valid 6-digit code";

export const validateDateTimeOrder = (startDate, endDate) => {
  if (!startDate || !endDate) return null;
  const start = new Date(startDate).getTime();
  const end = new Date(endDate).getTime();
  if (!Number.isFinite(start) || !Number.isFinite(end)) {
    return "Please enter valid dates.";
  }
  return start <= end ? null : "End date must be after start date.";
};

export const validateFile = (
  file,
  { allowedExtensions, maxSize, label = "File" } = {}
) => {
  const requiredError = validateRequiredValue(file, label);
  if (requiredError) return requiredError;

  if (
    allowedExtensions?.length &&
    !allowedExtensions.some((extension) =>
      file.name.toLowerCase().endsWith(extension.toLowerCase())
    )
  ) {
    return `${label} type is not supported`;
  }

  if (maxSize && file.size > maxSize) {
    return `${label} must be less than ${Math.floor(maxSize / (1024 * 1024))}MB`;
  }

  return null;
};

export const validateEmail = (email) => {
  if (!email?.trim()) {
    return "Email is required";
  }
  if (!/^[^\s@]+@[^\s@]{1,253}\.[^\s@]{2,}$/.test(email)) {
    return "Invalid email format";
  }
  return null;
};

export const validateOptionalEmail = (email) => {
  if (!email?.trim()) return null;
  return validateEmail(email);
};

export const validateAgentEmailForm = (formData) =>
  validateRequiredValue(formData.reciever_name, "Recipient name") ||
  validateRequiredValue(formData.reciever_email, "Recipient email") ||
  validateEmail(formData.reciever_email) ||
  validateTextInput(formData.reciever_name, "Recipient name");

export const validateName = (name) => {
  if (!name?.trim()) {
    return "Name is required";
  }
  const textError = validateTextInput(name, "Name");
  if (textError) return textError;
  if (!/^[a-zA-Z\s'-]+$/.test(name.trim())) {
    return "Name can only contain letters, spaces, hyphens, and apostrophes";
  }
  const nameLength = name.trim().replace(/\s/g, "").length;
  if (nameLength < 3) {
    return "Name must be at least 3 characters";
  }
  if (nameLength > 30) {
    return "Name cannot exceed 30 characters";
  }
  return null;
};

export const validateOrganizationName = (name) => {
  if (!name?.trim()) {
    return "Organization name is required";
  }
  const textError = validateTextInput(name, "Organization name");
  if (textError) return textError;
  if (!/^[a-zA-Z\s'.-]+$/.test(name.trim())) {
    return "Organization name can only contain letters, spaces, periods, hyphens, and apostrophes";
  }
  const nameLength = name.trim().replace(/\s/g, "").length;
  if (nameLength < 3) {
    return "Organization name must be at least 3 characters";
  }
  if (nameLength > 30) {
    return "Organization name cannot exceed 30 characters";
  }
  return null;
};

export const validatePhone = (phone) => {
  if (!phone) {
    return "Phone number is required";
  }
  if (!isValidPhoneNumber(phone)) {
    return "Please enter a valid phone number";
  }
  return null;
};

export const validateOptionalPhone = (phone) => {
  if (phone && !isValidPhoneNumber(phone)) {
    return "Please enter a valid phone number";
  }
  return null;
};

export const validateSecondaryPhone = (phone) => {
  if (phone && !isValidPhoneNumber(phone)) {
    return "Please enter a valid secondary phone number";
  }
  return null;
};

export const validateAddressFields = (
  addressType,
  country,
  state,
  city,
  locality
) => {
  const errors = {};

  if (!country) {
    errors[`${addressType.toLowerCase()}Country`] =
      `${addressType} country is required`;
  }
  if (!state) {
    errors[`${addressType.toLowerCase()}State`] =
      `${addressType} state is required`;
  }
  if (!city) {
    errors[`${addressType.toLowerCase()}City`] =
      `${addressType} city is required`;
  }
  if (!locality) {
    errors[`${addressType.toLowerCase()}Locality`] =
      `${addressType} locality is required`;
  }

  return errors;
};

export const validateBasicUserInfo = (formData) => {
  const errors = {};

  const emailError = validateEmail(formData.email);
  if (emailError) errors.email = emailError;

  const nameError = validateName(formData.name);
  if (nameError) errors.name = nameError;

  const phoneError = validatePhone(formData.phone);
  if (phoneError) errors.phone = phoneError;

  return errors;
};

export const validateOrganizationInfo = (formData, isSameAddress = false) => {
  const errors = {};

  // Basic info
  const emailError = validateEmail(formData.email);
  if (emailError) errors.email = emailError;

  const nameError = validateOrganizationName(formData.name);
  if (nameError) errors.name = nameError;

  const phoneError = validatePhone(formData.phone);
  if (phoneError) errors.phone = phoneError;

  const secondaryPhoneError = validateSecondaryPhone(formData.secondaryPhone);
  if (secondaryPhoneError) errors.secondaryPhone = secondaryPhoneError;

  // Permanent address
  Object.assign(
    errors,
    validateAddressFields(
      "Permanent",
      formData.permanentCountry,
      formData.permanentState,
      formData.permanentCity,
      formData.permanentLocality
    )
  );

  // Temporary address (only if different)
  if (!isSameAddress) {
    Object.assign(
      errors,
      validateAddressFields(
        "Temporary",
        formData.temporaryCountry,
        formData.temporaryState,
        formData.temporaryCity,
        formData.temporaryLocality
      )
    );
  }

  return errors;
};

export const validateLoginForm = (formData) => {
  const errors = {};
  const emailError = validateEmail(formData.email);
  if (emailError) errors.email = emailError;
  const passwordError = validateRequiredValue(formData.password, "Password");
  if (passwordError) errors.password = passwordError;
  return errors;
};

export const validateForgotPasswordForm = (formData) => {
  const emailError = validateEmail(formData.email);
  return emailError ? { email: emailError } : {};
};

export const validateResetPasswordForm = (formData) => {
  const errors = {};
  const otpError = validateOtp(formData.otp);
  if (otpError) errors.otp = otpError;

  const confirmationError =
    formData.newPassword &&
    formData.confirmPassword &&
    validatePasswordConfirmation(
      formData.newPassword,
      formData.confirmPassword
    );
  if (confirmationError) {
    errors.confirmPassword = "New Password and Confirm Password do not match";
    return errors;
  }

  const passwordRequiredError = validateRequiredValue(
    formData.newPassword,
    "New Password"
  );
  if (passwordRequiredError) {
    errors.newPassword = passwordRequiredError;
  } else {
    const passwordError = validatePasswordStrength(formData.newPassword);
    if (passwordError) errors.newPassword = passwordError;
  }

  const confirmationRequiredError = validateRequiredValue(
    formData.confirmPassword,
    "Confirm Password"
  );
  if (confirmationRequiredError) {
    errors.confirmPassword = confirmationRequiredError;
  }

  return errors;
};

export const validateChangePasswordForm = (formData) => {
  if (
    validateRequiredValue(formData.currentPassword, "Current Password") ||
    validateRequiredValue(formData.newPassword, "New Password") ||
    validateRequiredValue(formData.confirmPassword, "Confirm Password")
  ) {
    return { form: "All fields are required" };
  }

  const confirmationError = validatePasswordConfirmation(
    formData.newPassword,
    formData.confirmPassword
  );
  if (confirmationError) return { confirmPassword: confirmationError };

  const passwordError = validatePasswordStrength(formData.newPassword);
  if (passwordError) return { newPassword: passwordError };

  if (formData.currentPassword === formData.newPassword) {
    return { newPassword: "New password must be different" };
  }

  return {};
};

export const validateProfileForm = (formData) => {
  const errors = {};
  const nameError = validateName(formData.name);
  if (nameError) errors.name = nameError;
  const phoneRequiredError = validateRequiredValue(
    formData.phone,
    "Phone Number"
  );
  const phoneError =
    phoneRequiredError || validateOptionalPhone(formData.phone);
  if (phoneError) errors.phone = phoneError;
  const secondaryPhoneError = validateSecondaryPhone(formData.secondaryPhone);
  if (secondaryPhoneError) errors.secondaryPhone = secondaryPhoneError;
  return errors;
};

export const validateExpertForm = (formData) => {
  const errors = {};
  const emailError = validateEmail(formData.email);
  if (emailError) errors.email = emailError;
  const nameError = validateName(formData.name);
  if (nameError) errors.name = nameError;
  const phoneError = validateOptionalPhone(formData.phone);
  if (phoneError) errors.phone = phoneError;
  const secondaryPhoneError = validateSecondaryPhone(formData.secondaryPhone);
  if (secondaryPhoneError) errors.secondaryPhone = secondaryPhoneError;

  if (
    formData.phone &&
    formData.secondaryPhone &&
    formData.phone.replace(/^\+/, "") ===
      formData.secondaryPhone.replace(/^\+/, "")
  ) {
    errors.secondaryPhone =
      "Secondary phone cannot be the same as primary phone";
  }

  return errors;
};

export const validateOrgUserForm = (
  formData,
  { isSuperAdminUser, isEdit } = {}
) => {
  const errors = {};
  const nameError = validateName(formData.name);
  if (nameError) errors.name = nameError;
  const designationError = validateDesignation(formData.designation);
  if (designationError) errors.designation = designationError;
  const emailError = validateEmail(formData.email);
  if (emailError) errors.email = emailError;
  const phoneError = validateOptionalPhone(formData.phone);
  if (phoneError) errors.phone = phoneError;
  const secondaryPhoneError = validateSecondaryPhone(formData.secondaryPhone);
  if (secondaryPhoneError) errors.secondaryPhone = secondaryPhoneError;

  if (
    formData.phone &&
    formData.secondaryPhone &&
    formData.phone.replace(/^\+/, "") ===
      formData.secondaryPhone.replace(/^\+/, "")
  ) {
    errors.secondaryPhone =
      "Secondary phone cannot be the same as primary phone";
  }

  const roleError = validateRequiredValue(formData.role, "Role");
  if (roleError) errors.role = roleError;

  if (
    isSuperAdminUser &&
    !isEdit &&
    [
      ROLE_ORG_ADMIN,
      ROLE_ORG_AUDITOR,
      ROLE_ORG_EXPERT,
      ROLE_ORG_IT_ADMIN,
      ROLE_ORG_FRAMEWORK_SPECIALIST,
    ].includes(formData.role) &&
    !formData.tenantId
  ) {
    errors.tenantId = "Organization is required";
  }

  return errors;
};

export const validateOrganizationManageForm = (formData, isSameAddress) => {
  const errors = {};
  const emailError = validateEmail(formData.email);
  if (emailError) errors.email = emailError;
  const nameError = validateOrganizationName(formData.name);
  if (nameError) errors.name = nameError;
  const phoneError = validateOptionalPhone(formData.phone);
  if (phoneError) errors.phone = phoneError;
  const secondaryPhoneError = validateSecondaryPhone(formData.secondaryPhone);
  if (secondaryPhoneError) errors.secondaryPhone = secondaryPhoneError;

  Object.assign(
    errors,
    validateAddressFields(
      "Permanent",
      formData.permanentCountry,
      formData.permanentState,
      formData.permanentCity,
      formData.permanentLocality
    )
  );

  if (!isSameAddress) {
    Object.assign(
      errors,
      validateAddressFields(
        "Temporary",
        formData.temporaryCountry,
        formData.temporaryState,
        formData.temporaryCity,
        formData.temporaryLocality
      )
    );
  }

  const permanentLocalityError = validateTextInput(
    formData.permanentLocality,
    "Permanent locality"
  );
  if (permanentLocalityError) errors.permanentLocality = permanentLocalityError;

  if (!isSameAddress) {
    const temporaryLocalityError = validateTextInput(
      formData.temporaryLocality,
      "Temporary locality"
    );
    if (temporaryLocalityError)
      errors.temporaryLocality = temporaryLocalityError;
  }

  return errors;
};
