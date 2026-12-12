/* eslint-disable react/prop-types */

import { Suspense } from "react";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";

export default function LazyBoundary({
  children,
  fallback = <LoadingSpinner className="py-8" />,
}) {
  return <Suspense fallback={fallback}>{children}</Suspense>;
}
