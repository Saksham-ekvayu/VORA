/* eslint-disable react/prop-types */

import Icon from "@/components/custom/icon/Icon";
import { useTheme } from "next-themes";
import { Toaster as Sonner } from "sonner";

const Toaster = ({ ...props }) => {
  const { theme = "system" } = useTheme();

  return (
    <Sonner
      theme={theme}
      className="toaster group"
      icons={{
        success: <Icon name="verified" size="16px" className="size-4" />,
        info: <Icon name="info" size="16px" className="size-4" />,
        warning: <Icon name="warning" size="16px" className="size-4" />,
        error: <Icon name="close-circle" size="16px" className="size-4" />,
        loading: (
          <Icon name="loader" size="16px" className="size-4 animate-spin" />
        ),
      }}
      style={{
        zIndex: 2147483647,
        pointerEvents: "auto",
        "--normal-bg": "var(--popover)",
        "--normal-text": "var(--popover-foreground)",
        "--normal-border": "var(--border)",
        "--border-radius": "var(--radius)",
      }}
      {...props}
    />
  );
};

export { Toaster };
