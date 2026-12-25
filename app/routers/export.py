from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..deps import get_current_user

router = APIRouter(prefix="/api", tags=["export"])


@router.get("/export")
def export_data(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """A full, human-readable JSON backup of everything this user owns — every
    habit and activity (including yearly goals and parent-habit links) and
    every day ever logged for them. Not paginated/filtered by date on purpose:
    this is meant as a complete point-in-time snapshot, not an API for the app
    itself to consume."""
    habits = db.query(models.Habit).filter(models.Habit.user_id == user.id).order_by(models.Habit.created_at).all()
    activities = (
        db.query(models.Activity)
        .filter(models.Activity.user_id == user.id)
        .order_by(models.Activity.created_at)
        .all()
    )
    habit_ids = [h.id for h in habits]
    activity_ids = [a.id for a in activities]

    habit_logs = (
        db.query(models.HabitLog)
        .filter(models.HabitLog.habit_id.in_(habit_ids))
        .order_by(models.HabitLog.log_date)
        .all()
        if habit_ids
        else []
    )
    activity_logs = (
        db.query(models.ActivityLog)
        .filter(models.ActivityLog.activity_id.in_(activity_ids))
        .order_by(models.ActivityLog.log_date)
        .all()
        if activity_ids
        else []
    )

    return {
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "user_email": user.email,
        "habits": [
            {"id": h.id, "name": h.name, "created_at": h.created_at.isoformat()}
            for h in habits
        ],
        "activities": [
            {
                "id": a.id,
                "name": a.name,
                "unit": a.unit,
                "target": a.target,
                "step": a.step,
                "yearly_goal": a.yearly_goal,
                "parent_habit_id": a.parent_habit_id,
                "created_at": a.created_at.isoformat(),
            }
            for a in activities
        ],
        "habit_logs": [
            {"habit_id": log.habit_id, "date": log.log_date.isoformat(), "done": log.done}
            for log in habit_logs
        ],
        "activity_logs": [
            {"activity_id": log.activity_id, "date": log.log_date.isoformat(), "value": log.value}
            for log in activity_logs
        ],
    }
