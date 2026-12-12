/* eslint-disable react/prop-types */
import Icon from "@/components/custom/icon/Icon";
import { Button } from "@/components/ui/button";
import { Link } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";

/**
 * CategoryAccessCheck component
 * Renders loading spinner or empty warning if the user has no approved framework categories.
 *
 * @param {object} props
 * @param {boolean} props.loading - Loading state
 * @param {Array} props.approvedCategories - Transformed accessible categories list
 */
export default function CategoryAccessCheck({ loading, approvedCategories }) {
  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="flex items-center gap-3">
          <div className="w-6 h-6 border-2 border-primary border-t-transparent rounded animate-spin"></div>
          <span className="text-muted-foreground">
            Loading approved categories...
          </span>
        </div>
      </div>
    );
  }

  if (approvedCategories.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-5 rounded border border-dashed">
        <div className="h-20 w-20 bg-warning/10 rounded flex items-center justify-center mb-5 ring-8 ring-warning/5">
          <Icon name="warning" size="40px" className="text-warning" />
        </div>
        <h3 className="text-xl font-semibold text-foreground mb-2 text-center tracking-tight">
          Access Restricted
        </h3>
        <p className="text-sm text-muted-foreground text-center leading-relaxed px-5">
          You don&apos;t have approved access to any framework categories yet.
          Contact your administrator or request access to continue.
        </p>
        <Button asChild className="shadow-sm mt-5" size="sm">
          <Link to={ROUTES.frameworks.categories}>Request Category Access</Link>
        </Button>
      </div>
    );
  }

  return null;
}
