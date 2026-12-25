from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user

router = APIRouter(prefix="/api/habits", tags=["habits"])


def _get_owned_habit(db: Session, habit_id: int, user: models.User) -> models.Habit:
    habit = db.get(models.Habit, habit_id)
    if not habit or habit.user_id != user.id:
        raise HTTPException(status_code=404, detail="Habit not found")
    return habit


def _detach_sub_activities(db: Session, habit_id: int) -> None:
    """Un-links any activities that had this habit as their parent, instead of
    deleting them, before the habit itself is removed/converted."""
    db.query(models.Activity).filter(models.Activity.parent_habit_id == habit_id).update(
        {"parent_habit_id": None}
    )


@router.get("", response_model=list[schemas.HabitOut])
def list_habits(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return db.query(models.Habit).filter(models.Habit.user_id == user.id).order_by(models.Habit.created_at).all()


@router.post("", response_model=schemas.HabitOut)
def create_habit(
    payload: schemas.HabitCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    habit = models.Habit(user_id=user.id, name=payload.name)
    db.add(habit)
    db.commit()
    db.refresh(habit)
    return habit


@router.patch("/{habit_id}", response_model=schemas.HabitOut)
def update_habit(
    habit_id: int,
    payload: schemas.HabitUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    habit = _get_owned_habit(db, habit_id, user)
    if payload.name is not None:
        habit.name = payload.name
    db.commit()
    db.refresh(habit)
    return habit


@router.delete("/{habit_id}", status_code=204)
def delete_habit(
    habit_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    habit = _get_owned_habit(db, habit_id, user)
    _detach_sub_activities(db, habit_id)
    db.delete(habit)
    db.commit()


@router.post("/{habit_id}/convert", response_model=schemas.ActivityOut)
def convert_habit_to_activity(
    habit_id: int,
    payload: schemas.HabitConvertRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Switches a yes/no habit into a numeric activity. Past check-ins do not carry
    over as numbers, tracking starts fresh under the new activity."""
    habit = _get_owned_habit(db, habit_id, user)
    _detach_sub_activities(db, habit_id)
    activity = models.Activity(
        user_id=user.id,
        name=habit.name,
        unit=payload.unit,
        target=payload.target,
        step=payload.step,
        yearly_goal=None,
    )
    db.add(activity)
    db.delete(habit)
    db.commit()
    db.refresh(activity)
    return activity
