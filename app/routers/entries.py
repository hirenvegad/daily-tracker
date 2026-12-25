from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user
from ..routers.activities import _get_owned_activity
from ..routers.habits import _get_owned_habit

router = APIRouter(prefix="/api/entries", tags=["entries"])


def _day_entry(db: Session, user: models.User, day: date) -> schemas.DayEntry:
    habit_ids = [h.id for h in db.query(models.Habit.id).filter(models.Habit.user_id == user.id)]
    activity_ids = [a.id for a in db.query(models.Activity.id).filter(models.Activity.user_id == user.id)]

    habits = {}
    if habit_ids:
        for log in (
            db.query(models.HabitLog)
            .filter(models.HabitLog.habit_id.in_(habit_ids), models.HabitLog.log_date == day)
            .all()
        ):
            habits[log.habit_id] = log.done

    activities = {}
    if activity_ids:
        for log in (
            db.query(models.ActivityLog)
            .filter(models.ActivityLog.activity_id.in_(activity_ids), models.ActivityLog.log_date == day)
            .all()
        ):
            activities[log.activity_id] = log.value

    return schemas.DayEntry(habits=habits, activities=activities)


@router.get("/day/{log_date}", response_model=schemas.DayEntry)
def get_day_entry(
    log_date: date,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    return _day_entry(db, user, log_date)


@router.put("/day/{log_date}/habit/{habit_id}", response_model=schemas.DayEntry)
def set_habit_log(
    log_date: date,
    habit_id: int,
    payload: schemas.HabitLogUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    _get_owned_habit(db, habit_id, user)
    log = (
        db.query(models.HabitLog)
        .filter(models.HabitLog.habit_id == habit_id, models.HabitLog.log_date == log_date)
        .first()
    )
    if not log:
        log = models.HabitLog(habit_id=habit_id, log_date=log_date, done=payload.done)
        db.add(log)
    else:
        log.done = payload.done
    db.commit()
    return _day_entry(db, user, log_date)


def _recompute_habit_tick(db: Session, habit_id: int, log_date: date) -> None:
    """A habit's checked state is derived from its sub-activities: ticked for a day
    iff at least one sub-activity meets its daily target that day. Recomputed after
    every sub-activity log write, so completing one ticks the habit, and undoing the
    last sub-activity that was meeting target un-ticks it again — but it stays ticked
    if a sibling sub-activity is still meeting its own target."""
    siblings = db.query(models.Activity).filter(models.Activity.parent_habit_id == habit_id).all()
    if not siblings:
        return
    sibling_ids = [s.id for s in siblings]
    values = {
        log.activity_id: log.value
        for log in db.query(models.ActivityLog).filter(
            models.ActivityLog.activity_id.in_(sibling_ids),
            models.ActivityLog.log_date == log_date,
        )
    }
    any_done = any(values.get(s.id, 0) >= s.target for s in siblings)

    habit_log = (
        db.query(models.HabitLog)
        .filter(models.HabitLog.habit_id == habit_id, models.HabitLog.log_date == log_date)
        .first()
    )
    if habit_log:
        habit_log.done = any_done
    elif any_done:
        db.add(models.HabitLog(habit_id=habit_id, log_date=log_date, done=True))


@router.put("/day/{log_date}/activity/{activity_id}", response_model=schemas.DayEntry)
def set_activity_log(
    log_date: date,
    activity_id: int,
    payload: schemas.ActivityLogUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    activity = _get_owned_activity(db, activity_id, user)
    log = (
        db.query(models.ActivityLog)
        .filter(models.ActivityLog.activity_id == activity_id, models.ActivityLog.log_date == log_date)
        .first()
    )
    if not log:
        log = models.ActivityLog(activity_id=activity_id, log_date=log_date, value=payload.value)
        db.add(log)
    else:
        log.value = payload.value
    db.commit()

    if activity.parent_habit_id is not None:
        _recompute_habit_tick(db, activity.parent_habit_id, log_date)
        db.commit()

    return _day_entry(db, user, log_date)


@router.get("/range", response_model=list[schemas.RangeEntry])
def get_range(
    start: date = Query(...),
    end: date = Query(...),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    if end < start:
        raise HTTPException(status_code=400, detail="end must not be before start")

    habit_ids = [h.id for h in db.query(models.Habit.id).filter(models.Habit.user_id == user.id)]
    activity_ids = [a.id for a in db.query(models.Activity.id).filter(models.Activity.user_id == user.id)]

    by_date: dict[date, dict] = {}

    def bucket(d: date) -> dict:
        return by_date.setdefault(d, {"habits": {}, "activities": {}})

    if habit_ids:
        for log in (
            db.query(models.HabitLog)
            .filter(
                models.HabitLog.habit_id.in_(habit_ids),
                models.HabitLog.log_date >= start,
                models.HabitLog.log_date <= end,
            )
            .all()
        ):
            bucket(log.log_date)["habits"][log.habit_id] = log.done

    if activity_ids:
        for log in (
            db.query(models.ActivityLog)
            .filter(
                models.ActivityLog.activity_id.in_(activity_ids),
                models.ActivityLog.log_date >= start,
                models.ActivityLog.log_date <= end,
            )
            .all()
        ):
            bucket(log.log_date)["activities"][log.activity_id] = log.value

    return [
        schemas.RangeEntry(log_date=d, habits=v["habits"], activities=v["activities"])
        for d, v in sorted(by_date.items())
    ]
