from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user

router = APIRouter(prefix="/api/goals", tags=["goals"])


@router.get("/progress", response_model=list[schemas.GoalProgress])
def goal_progress(
    year: int = Query(default=None),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Yearly goals are activity-only. `year` may be any past year too (not just
    the current one) — days_elapsed is capped at Dec 31 for completed years, so
    this doubles as the "view a completed year" endpoint."""
    today = date.today()
    year = year or today.year
    year_start = date(year, 1, 1)
    year_end_cap = today if year == today.year else date(year, 12, 31)
    days_elapsed = (year_end_cap - year_start).days + 1

    results: list[schemas.GoalProgress] = []

    activities = (
        db.query(models.Activity)
        .filter(models.Activity.user_id == user.id, models.Activity.yearly_goal.isnot(None))
        .all()
    )
    for activity in activities:
        done = (
            db.query(func.coalesce(func.sum(models.ActivityLog.value), 0))
            .filter(
                models.ActivityLog.activity_id == activity.id,
                models.ActivityLog.log_date >= year_start,
                models.ActivityLog.log_date <= year_end_cap,
            )
            .scalar()
            or 0
        )
        results.append(
            schemas.GoalProgress(
                type="activity",
                id=activity.id,
                name=activity.name,
                unit=activity.unit,
                yearly_goal=activity.yearly_goal,
                done=round(float(done), 2),
                days_elapsed=days_elapsed,
                year=year,
                parent_habit_id=activity.parent_habit_id,
            )
        )

    return results
