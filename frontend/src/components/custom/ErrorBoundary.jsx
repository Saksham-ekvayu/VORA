import React, { Component } from "react";
import Icon from "@/components/custom/icon/Icon";
import { Button } from "@/components/ui/button";
import { ROUTE_PATHS } from "@/routes/constants/route.constant";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
  CardFooter,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

/**
 * Modern Fallback UI displayed when an error is caught.
 * Uses shadcn/ui primitives (Card, Button, Badge) for consistent styling.
 */
export function ErrorFallback({
  error,
  errorInfo,
  resetError,
  onBack,
  backLabel = "Back",
  title = "Something went wrong",
  description = "An unexpected error occurred while rendering this section. You can try again, reload the page, or return to the dashboard.",
  badgeLabel = "Application Error",
  variant = "page", // "full" | "page" | "card"
  showHomeButton = true,
}) {
  const [showDetails, setShowDetails] = React.useState(false);
  const [copied, setCopied] = React.useState(false);

  const errorMessage =
    typeof error === "string" ? error : error?.message || "Unknown error";
  const errorStack = error?.stack || "";
  const componentStack = errorInfo?.componentStack || "";

  const handleCopyDetails = async () => {
    const textToCopy = `Error: ${errorMessage}\n\nStack:\n${errorStack}\n\nComponent Stack:\n${componentStack}`;
    try {
      await navigator.clipboard.writeText(textToCopy);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Fallback if clipboard API fails
      const textarea = document.createElement("textarea");
      textarea.value = textToCopy;
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand("copy");
      textarea.remove();
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleReload = () => {
    window.location.reload();
  };

  const handleGoHome = () => {
    window.location.href = ROUTE_PATHS.DASHBOARD;
  };

  if (variant === "card") {
    return (
      <Card className="p-2 border-destructive/30 bg-destructive/5 text-foreground flex flex-col">
        <div className="flex items-center justify-between ">
          <div className="flex items-center text-destructive font-medium text-sm">
            <Icon name="warning" size="16px" className="shrink-0" />
            <span>Failed to load this section</span>
          </div>
          <Badge variant="destructive" className="text-[10px] uppercase">
            Error
          </Badge>
        </div>
        <p className="text-xs text-muted-foreground">{errorMessage}</p>
        <div className="flex items-center pt-1">
          {resetError && (
            <Button
              onClick={resetError}
              variant="destructive"
              size="sm"
              className="gap-1.5"
            >
              <Icon name="refresh" size="12px" />
              Retry
            </Button>
          )}
          <Button
            onClick={handleReload}
            variant="outline"
            size="sm"
            className="gap-1.5"
          >
            <Icon name="refresh" size="12px" />
            Reload
          </Button>
        </div>
      </Card>
    );
  }

  const isFull = variant === "full";

  return (
    <div
      className={`w-full flex items-center justify-center p-4 transition-all duration-300 ${
        isFull ? "min-h-screen bg-background" : "min-h-[calc(100vh-180px)] py-6"
      }`}
    >
      <div className="w-full max-w-xl mx-auto">
        <Card className="relative overflow-hidden border border-border bg-card/95 backdrop-blur-md p-5 gap-4 text-center transition-all">
          {/* Decorative ambient background accent */}
          <div className="absolute -top-24 -left-24 w-48 h-48 bg-destructive/10 rounded blur-3xl pointer-events-none" />
          <div className="absolute -bottom-24 -right-24 w-48 h-48 bg-amber-500/10 rounded blur-3xl pointer-events-none" />

          {/* Icon & Badge */}
          <div className="flex flex-col items-center gap-2.5">
            <div className="relative flex h-14 w-14 items-center justify-center rounded bg-destructive/10 border border-destructive/20 text-destructive animate-in zoom-in-95 duration-200">
              <Icon name="warning" size="28px" />
            </div>

            <Badge
              variant="destructive"
              className="px-2.5 py-0.5 text-[11px] font-semibold tracking-wide uppercase"
            >
              {badgeLabel}
            </Badge>
          </div>

          {/* Heading and Description */}
          <CardHeader className="p-0 gap-1">
            <CardTitle className="text-xl font-bold tracking-tight text-foreground">
              {title}
            </CardTitle>
            <CardDescription className="text-sm text-muted-foreground max-w-md mx-auto leading-relaxed">
              {description}
            </CardDescription>
          </CardHeader>

          {/* Main Action Buttons */}
          <CardContent className="p-0">
            <div className="flex flex-wrap items-center justify-center gap-2.5">
              {onBack && (
                <Button
                  type="button"
                  onClick={onBack}
                  variant="outline"
                  className="gap-1.5"
                  size="sm"
                >
                  <Icon name="chevron-left" size="15px" />
                  {backLabel}
                </Button>
              )}

              {resetError && (
                <Button
                  type="button"
                  onClick={resetError}
                  size="sm"
                  variant="destructive"
                  className="gap-1.5"
                >
                  <Icon name="refresh" size="15px" />
                  Try Again
                </Button>
              )}

              <Button
                type="button"
                size="sm"
                onClick={handleReload}
                variant="outline"
                className="gap-1.5"
              >
                <Icon name="refresh" size="15px" />
                Reload Page
              </Button>

              {showHomeButton && (
                <Button
                  type="button"
                  size="sm"
                  onClick={handleGoHome}
                  className="gap-1.5"
                >
                  <Icon name="home" size="15px" />
                  Go to Dashboard
                </Button>
              )}
            </div>
          </CardContent>

          {/* Technical Details Accordion */}
          <CardFooter className="p-0 pt-3 border-t border-border/80 flex-col items-stretch text-left">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => setShowDetails(!showDetails)}
              className="w-full flex items-center justify-between text-xs font-medium text-muted-foreground hover:text-foreground h-8 px-2"
            >
              <span className="flex items-center gap-1.5">
                <Icon name="bug" size="14px" />
                {showDetails
                  ? "Hide Technical Details"
                  : "View Technical Details"}
              </span>
              {showDetails ? (
                <Icon name="chevron-up" size="16px" />
              ) : (
                <Icon name="chevron-down" size="16px" />
              )}
            </Button>

            {showDetails && (
              <div className="mt-3 w-full animate-in fade-in-50 duration-200">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-[11px] font-semibold text-muted-foreground uppercase tracking-wider">
                    Error Log
                  </span>
                  <Button
                    type="button"
                    variant="outline"
                    size="xs"
                    onClick={handleCopyDetails}
                    className="gap-1 text-xs"
                  >
                    {copied ? (
                      <>
                        <Icon
                          name="check"
                          size="14px"
                          className="text-emerald-500"
                        />
                        <span className="text-emerald-500">Copied</span>
                      </>
                    ) : (
                      <>
                        <Icon name="copy" size="14px" />
                        <span>Copy Details</span>
                      </>
                    )}
                  </Button>
                </div>

                <div className="max-h-56 overflow-auto rounded bg-slate-950 dark:bg-black p-2 text-xs font-mono text-rose-300 border border-slate-800">
                  <div className="font-semibold text-rose-400 mb-1 break-all">
                    {errorMessage}
                  </div>
                  {errorStack && (
                    <pre className="text-[11px] text-slate-400 whitespace-pre-wrap break-all mt-2">
                      {errorStack}
                    </pre>
                  )}
                  {componentStack && (
                    <div className="mt-3 pt-2 border-t border-slate-800 text-[10px] text-slate-500">
                      <div className="font-semibold text-slate-400 mb-1">
                        Component Tree:
                      </div>
                      <pre className="whitespace-pre-wrap break-all">
                        {componentStack}
                      </pre>
                    </div>
                  )}
                </div>
              </div>
            )}
          </CardFooter>
        </Card>
      </div>
    </div>
  );
}

/**
 * Robust React Class Error Boundary Component
 */
export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = {
      hasError: false,
      error: null,
      errorInfo: null,
    };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    this.setState({ errorInfo });

    // Optional user logging callback
    if (typeof this.props.onError === "function") {
      try {
        this.props.onError(error, errorInfo);
      } catch (loggingError) {
        console.error("ErrorBoundary onError callback failed:", loggingError);
      }
    }

    // Standard console error for debugging
    console.error("ErrorBoundary caught an unhandled error:", error, errorInfo);
  }

  componentDidUpdate(prevProps) {
    // If resetKeys prop is provided (e.g. [location.pathname]), reset on change
    if (this.state.hasError && this.props.resetKeys) {
      const hasChanged = this.props.resetKeys.some(
        (key, idx) => key !== prevProps.resetKeys?.[idx]
      );
      if (hasChanged) {
        this.resetError();
      }
    }
  }

  resetError = () => {
    if (typeof this.props.onReset === "function") {
      try {
        this.props.onReset();
      } catch (resetCallbackError) {
        console.error(
          "ErrorBoundary onReset callback failed:",
          resetCallbackError
        );
      }
    }
    this.setState({
      hasError: false,
      error: null,
      errorInfo: null,
    });
  };

  render() {
    if (this.state.hasError) {
      // 1. Custom fallback render prop function
      if (typeof this.props.fallback === "function") {
        return this.props.fallback({
          error: this.state.error,
          errorInfo: this.state.errorInfo,
          resetError: this.resetError,
        });
      }

      // 2. Custom fallback React node
      if (this.props.fallback) {
        return this.props.fallback;
      }

      // 3. Default modern ErrorFallback
      return (
        <ErrorFallback
          error={this.state.error}
          errorInfo={this.state.errorInfo}
          resetError={this.resetError}
          title={this.props.title}
          description={this.props.description}
          variant={this.props.variant || "page"}
          showHomeButton={this.props.showHomeButton ?? true}
        />
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
