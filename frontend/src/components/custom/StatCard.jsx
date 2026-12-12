import Icon from "@/components/custom/icon/Icon";
import { cn } from "@/lib/utils";
import { Link } from "react-router-dom";

export default function StatCard({
  icon,
  iconColor = "text-primary",
  iconBg = "bg-primary/10",
  borderColor = "border-primary/40",
  title,
  navigation,
  children,
  onClick,
}) {
  const Component = navigation ? Link : "div";
  const linkProps = navigation ? { to: navigation } : {};

  return (
    <Component
      {...linkProps}
      onClick={onClick}
      className={cn(
        "rounded border border-border bg-linear-to-br from-background to-card p-2.5 flex justify-between shadow-sm transition-shadow duration-300 hover:shadow-md hover:border-primary/50",
        navigation || onClick ? "cursor-pointer" : ""
      )}
    >
      <div className="flex flex-col gap-2 w-full">
        <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
          {title}
        </p>
        <div className="">{children}</div>
      </div>
      <span
        className={cn(
          "w-12 h-12 rounded shrink-0 flex items-center justify-center transition-transform duration-300 group-hover:scale-105 border",
          borderColor,
          iconBg,
          iconColor
        )}
      >
        <Icon name={icon} size="24px" />
      </span>
    </Component>
  );
}
