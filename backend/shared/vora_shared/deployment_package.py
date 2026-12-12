from typing import Any


def is_package_locked_for_review(package: Any) -> bool:
    expert_review = (
        package.get("expertReview") if isinstance(package, dict) else getattr(package, "expertReview", None)
    )
    status = (
        expert_review.get("status")
        if isinstance(expert_review, dict)
        else getattr(expert_review, "status", None)
    )
    return status in ("requested", "approved", "rejected")
