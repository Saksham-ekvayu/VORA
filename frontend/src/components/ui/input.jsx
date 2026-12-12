/* eslint-disable react/prop-types */

import Icon from "@/components/custom/icon/Icon";
import { cn } from "@/lib/utils";

const SKIP_AUTO_ICON_TYPES = new Set([
  "file",
  "hidden",
  "checkbox",
  "radio",
  "color",
  "range",
  "date",
  "datetime-local",
  "time",
]);

const INPUT_ICON_RULES = [
  { pattern: /(email|e-mail)/i, icon: "mail" },
  { pattern: /(password|passcode|pwd)/i, icon: "lock" },
  { pattern: /(recovery|otp|token|secret|mfa)/i, icon: "key-round" },
  { pattern: /(phone|mobile|contact)/i, icon: "phone" },
  { pattern: /\bsearch\b/i, icon: "search" },
  { pattern: /(url|link|website|endpoint|path)/i, icon: "link" },
  { pattern: /framework/i, icon: "layers" },
  { pattern: /category/i, icon: "folder" },
  { pattern: /(organization|company|\borg\b)/i, icon: "building-2" },
  { pattern: /(user|username|fullName|firstName|lastName)/i, icon: "user" },
  { pattern: /(version|\bcode\b)/i, icon: "hash" },
  {
    pattern: /(city|state|country|address|location|zip|postal)/i,
    icon: "map-pin",
  },
  { pattern: /(title|subject|label|description)/i, icon: "tag" },
];

const WRAPPER_CLASS_PATTERN =
  /^(m[trblxy]?|w|min-w|max-w|flex|grow|shrink|col-span)-|^grow$|^shrink$/;

const capitalizeInitialLetter = (value) =>
  value.replace(
    /^([^\p{L}]*)(\p{L})/u,
    (_, prefix, letter) => `${prefix}${letter.toLocaleUpperCase()}`
  );

function inferInputIcon(type, fieldIdentifier) {
  const normalizedType = type?.toLowerCase();
  if (normalizedType && SKIP_AUTO_ICON_TYPES.has(normalizedType)) {
    return null;
  }
  if (normalizedType === "email") return "mail";
  if (normalizedType === "password") return "lock";
  if (normalizedType === "tel") return "phone";
  if (normalizedType === "url") return "link";
  if (normalizedType === "search") return "search";

  const matched = INPUT_ICON_RULES.find((rule) =>
    rule.pattern.test(fieldIdentifier)
  );
  return matched ? matched.icon : null;
}

function splitInputClasses(className = "") {
  const wrapperClasses = [];
  const inputClasses = [];
  const normalizedClassName = typeof className === "string" ? className : "";

  for (const token of normalizedClassName.split(/\s+/).filter(Boolean)) {
    if (WRAPPER_CLASS_PATTERN.test(token)) {
      wrapperClasses.push(token);
    } else {
      inputClasses.push(token);
    }
  }

  return {
    wrapperClassName: wrapperClasses.join(" "),
    inputClassName: inputClasses.join(" "),
  };
}

function Input({
  className,
  type,
  onChange,
  capitalizeFirstLetter = true,
  leftIcon,
  ...props
}) {
  const normalizedType = type?.toLowerCase();
  const supportsTextCapitalization =
    !normalizedType || ["text", "tel"].includes(normalizedType);

  const fieldIdentifier =
    `${props.name || ""} ${props.id || ""} ${props.placeholder || ""}`.toLowerCase();
  const isExcludedField =
    props.autoCapitalize === "none" ||
    props.autoCapitalize === "off" ||
    /\b(path|url|link|email|password|username|token|code|key)\b/i.test(
      fieldIdentifier
    );

  const shouldCapitalize =
    capitalizeFirstLetter && supportsTextCapitalization && !isExcludedField;

  const hasCustomLeftPadding = /\bpl-\d+/.test(className || "");
  let resolvedIcon = null;
  if (typeof leftIcon === "string" && leftIcon.trim()) {
    resolvedIcon = leftIcon.trim();
  } else if (leftIcon === undefined && !hasCustomLeftPadding) {
    resolvedIcon = inferInputIcon(normalizedType, fieldIdentifier);
  }

  const handleChange = (event) => {
    if (shouldCapitalize && typeof event.target.value === "string") {
      const input = event.currentTarget;
      const originalValue = input.value;
      const normalizedValue = capitalizeInitialLetter(originalValue);

      if (normalizedValue !== originalValue) {
        const selectionStart = input.selectionStart;
        input.value = normalizedValue;
        if (selectionStart !== null) {
          input.setSelectionRange(selectionStart, selectionStart);
        }
      }
    }

    onChange?.(event);
  };

  const baseInputClasses =
    "file:text-foreground placeholder:text-muted-foreground selection:bg-primary selection:text-primary-foreground dark:bg-input/30 border-input h-9 w-full min-w-0 rounded border bg-transparent px-3 py-1 text-base shadow-xs transition-[color,box-shadow] outline-none file:inline-flex file:h-7 file:border-0 file:bg-transparent file:text-sm file:font-medium disabled:cursor-not-allowed disabled:opacity-50 md:text-sm focus-visible:border-ring focus-visible:ring-ring/50 focus-visible:ring-[3px] aria-invalid:ring-destructive/20 dark:aria-invalid:ring-destructive/40 aria-invalid:border-destructive";

  if (!resolvedIcon) {
    return (
      <input
        type={type}
        data-slot="input"
        className={cn(baseInputClasses, className)}
        onChange={handleChange}
        {...props}
      />
    );
  }

  const { wrapperClassName, inputClassName } = splitInputClasses(className);

  return (
    <div className={cn("relative flex items-center w-full", wrapperClassName)}>
      <Icon
        name={resolvedIcon}
        size="15px"
        className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground pointer-events-none shrink-0"
      />
      <input
        type={type}
        data-slot="input"
        className={cn(baseInputClasses, "pl-9", inputClassName)}
        onChange={handleChange}
        {...props}
      />
    </div>
  );
}

export { Input };
