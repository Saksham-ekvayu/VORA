/* eslint-disable react/prop-types */

function CardWrapper({ left, right, children, className = "" }) {
  const isFlexContainer = className.includes("flex flex-col");

  return (
    <div
      className={`rounded border border-border bg-card dark:bg-muted/40 shadow-sm ${className}`}
    >
      <div className="flex flex-wrap items-center justify-between border-b border-border px-2 py-1">
        <div className="text-lg font-semibold text-foreground shrink">
          {left}
        </div>
        <div className="flex items-center justify-end flex-wrap gap-2">
          {right}
        </div>
      </div>
      <div className={`p-2 ${isFlexContainer ? "flex-1 flex flex-col" : ""}`}>
        {children}
      </div>
    </div>
  );
}

export default CardWrapper;
