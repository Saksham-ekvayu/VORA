from sqlalchemy import select
from vora_shared.models import (
    DeploymentFramework,
    Framework,
    FrameworkAccess,
    FrameworkAssignment,
)


async def check_category_dependencies(session, category_id: str, category_code: str) -> dict[str, int]:
    """Check if any operational records, industry frameworks, or expert access depend on this category.

    Excludes soft-deleted records where applicable.
    """
    # 1. Industry / uploaded frameworks (filter out soft-deleted)
    frameworks_stmt = select(Framework).where(
        Framework.frameworkCategoryId == category_id,
        Framework.isDeleted.is_(False),
    )
    frameworks_res = await session.execute(frameworks_stmt)
    frameworks_count = len(frameworks_res.scalars().all())

    # 2. Deployment frameworks (filter out soft-deleted)
    deployment_stmt = select(DeploymentFramework).where(
        DeploymentFramework.frameworkCategoryId == category_id,
        DeploymentFramework.isDeleted.is_(False),
    )
    deployment_res = await session.execute(deployment_stmt)
    deployment_count = len(deployment_res.scalars().all())

    # 3. Organization framework assignments (filter out soft-deleted)
    assignment_stmt = select(FrameworkAssignment).where(
        FrameworkAssignment.frameworkCategoryId == category_id,
        FrameworkAssignment.isDeleted.is_(False),
    )
    assignment_res = await session.execute(assignment_stmt)
    assignment_count = len(assignment_res.scalars().all())

    # 4. Global expert access records (by category_id or category_code)
    access_stmt = select(FrameworkAccess).where(
        (FrameworkAccess.frameworkCategoryId == category_id)
        | (FrameworkAccess.frameworkCode == category_code)
    )
    access_res = await session.execute(access_stmt)
    access_count = len(access_res.scalars().all())

    return {
        "frameworks": frameworks_count,
        "deployment_frameworks": deployment_count,
        "assignments": assignment_count,
        "access_records": access_count,
    }


def _count_assigned_reviews(df_list, expert_id: str) -> int:
    """Helper to count assigned package reviews for an expert in deployment frameworks."""
    count = 0
    for df in df_list:
        for pkg in df.packages or []:
            rev = pkg.get("expertReview") if isinstance(pkg, dict) else getattr(pkg, "expertReview", None)
            assigned = (
                rev.get("assignedExpert") if isinstance(rev, dict) else getattr(rev, "assignedExpert", None)
            )
            if str(assigned or "") == expert_id:
                count += 1
    return count


async def check_access_dependencies(
    session,
    expert_id: str,
    category_id: str,
) -> dict[str, int]:
    """Check if any industry frameworks uploaded by this expert in this category,

    or deployed frameworks in this category with packages assigned to this expert exist.
    """
    # 1. Frameworks uploaded by this expert under this category
    fw_stmt = select(Framework).where(
        Framework.frameworkCategoryId == category_id,
        Framework.uploadedBy == expert_id,
        Framework.isDeleted.is_(False),
    )
    fw_res = await session.execute(fw_stmt)
    fw_count = len(fw_res.scalars().all())

    # 2. Deployment frameworks assigned to this expert for review in this category
    df_stmt = select(DeploymentFramework).where(
        DeploymentFramework.frameworkCategoryId == category_id,
        DeploymentFramework.isDeleted.is_(False),
    )
    df_res = await session.execute(df_stmt)
    review_count = _count_assigned_reviews(df_res.scalars().all(), expert_id)

    return {
        "frameworks": fw_count,
        "assigned_reviews": review_count,
    }


def build_dependency_conflict_reasons(
    dependencies: dict[str, int],
    labels: list[tuple[str, str, str]],
) -> list[str]:
    """Format non-zero dependency counts into human-readable conflict phrases."""
    reasons: list[str] = []
    for key, noun, suffix in labels:
        count = dependencies.get(key, 0)
        if count > 0:
            plural = "s" if count > 1 else ""
            reasons.append(f"{count} {noun}{plural}{suffix}")
    return reasons
