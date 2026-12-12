/* eslint-disable react/prop-types */

import { Input } from "@/components/ui/input";
import { useRef } from "react";

function OtpInput({ id, value, onChange, length = 6 }) {
  const inputRefs = useRef([]);

  const updateDigit = (index, digit) => {
    const nextValue = Array.from({ length }, (_, digitIndex) =>
      digitIndex === index ? digit : value[digitIndex] || ""
    ).join("");

    onChange(nextValue);
    if (digit && index < length - 1) {
      inputRefs.current[index + 1]?.focus();
    }
  };

  const handlePaste = (event) => {
    event.preventDefault();
    const pastedDigits = event.clipboardData
      .getData("text")
      .replace(/\D/g, "")
      .slice(0, length);

    if (!pastedDigits) return;

    onChange(pastedDigits.padEnd(length, "").slice(0, length));
    inputRefs.current[Math.min(pastedDigits.length, length - 1)]?.focus();
  };

  return (
    <div className="flex gap-2">
      {Array.from({ length }, (_, index) => (
        <Input
          key={`${id}-${index}`}
          leftIcon={false}
          ref={(element) => {
            inputRefs.current[index] = element;
          }}
          id={`${id}-${index + 1}`}
          type="text"
          inputMode="numeric"
          autoComplete={index === 0 ? "one-time-code" : "off"}
          aria-label={`Digit ${index + 1} of ${length}`}
          value={value[index] || ""}
          maxLength={1}
          onChange={(event) => {
            const digit = event.target.value.replace(/\D/g, "").slice(-1);
            updateDigit(index, digit);
          }}
          onKeyDown={(event) => {
            if (event.key === "Backspace" && !value[index] && index > 0) {
              inputRefs.current[index - 1]?.focus();
            } else if (event.key === "ArrowLeft" && index > 0) {
              inputRefs.current[index - 1]?.focus();
            } else if (event.key === "ArrowRight" && index < length - 1) {
              inputRefs.current[index + 1]?.focus();
            }
          }}
          onPaste={handlePaste}
          className="h-10 w-10 text-center font-mono text-lg"
        />
      ))}
    </div>
  );
}

export default OtpInput;
