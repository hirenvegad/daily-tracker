from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user
from .habits import _get_owned_habit

router = APIRouter(prefix="/api/activities", tags=["activities"])


def _get_owned_activity(db: Session, activity_id: int, user: models.User) -> models.Activity:
    activity = db.get(models.Activity, activity_id)
    if not activity or activity.user_id != user.id:
        raise HTTPException(status_code=404, detail="Activity not found")
    return activity


@router.get("", response_model=list[schemas.ActivityOut])
def list_activities(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return (
        db.query(models.Activity)
        .filter(models.Activity.user_id == user.id)
        .order_by(models.Activity.created_at)
        .all()
    )


@router.post("", response_model=schemas.ActivityOut)
def create_activity(
    payload: schemas.ActivityCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    if payload.parent_habit_id is not None:
        _get_owned_habit(db, payload.parent_habit_id, user)  # 404s if not owned
    activity = models.Activity(
        user_id=user.id,
        name=payload.name,
        unit=payload.unit,
        target=payload.target,
        step=payload.step,
        parent_habit_id=payload.parent_habit_id,
    )
    db.add(activity)
    db.commit()
    db.refresh(activity)
    return activity


@router.patch("/{activity_id}", response_model=schemas.ActivityOut)
def update_activity(
    activity_id: int,
    payload: schemas.ActivityUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    activity = _get_owned_activity(db, activity_id, user)
    if payload.name is not None:
        activity.name = payload.name
    if payload.unit is not None:
        activity.unit = payload.unit
    if payload.target is not None:
        activity.target = payload.target
    if payload.step is not None:
        activity.step = payload.step
    if payload.clear_yearly_goal:
        activity.yearly_goal = None
    elif payload.yearly_goal is not None:
        activity.yearly_goal = payload.yearly_goal
    if payload.clear_parent_habit:
        activity.parent_habit_id = None
    elif payload.parent_habit_id is not None:
        _get_owned_habit(db, payload.parent_habit_id, user)  # 404s if not owned
        activity.parent_habit_id = payload.parent_habit_id
    db.commit()
    db.refresh(activity)
    return activity


@router.delete("/{activity_id}", status_code=204)
def delete_activity(
    activity_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    activity = _get_owned_activity(db, activity_id, user)
    db.delete(activity)
    db.commit()
