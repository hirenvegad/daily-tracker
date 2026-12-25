from datetime import date

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- auth ----------
class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr


# ---------- habits ----------
class HabitCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class HabitUpdate(BaseModel):
    name: str | None = None


class HabitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class HabitConvertRequest(BaseModel):
    unit: str = "min"
    target: float = 10
    step: float = 1


# ---------- activities ----------
class ActivityCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    unit: str = "x"
    target: float = 1
    step: float = 1
    parent_habit_id: int | None = None  # makes this a sub-activity of that habit


class ActivityUpdate(BaseModel):
    name: str | None = None
    unit: str | None = None
    target: float | None = None
    step: float | None = None
    yearly_goal: float | None = None
    clear_yearly_goal: bool = False
    parent_habit_id: int | None = None
    clear_parent_habit: bool = False


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    unit: str
    target: float
    step: float
    yearly_goal: float | None
    parent_habit_id: int | None


# ---------- entries ----------
class DayEntry(BaseModel):
    habits: dict[int, bool] = {}
    activities: dict[int, float] = {}


class HabitLogUpdate(BaseModel):
    done: bool


class ActivityLogUpdate(BaseModel):
    value: float = Field(ge=0)


class RangeEntry(BaseModel):
    log_date: date
    habits: dict[int, bool]
    activities: dict[int, float]


# ---------- goals ----------
class GoalProgress(BaseModel):
    type: str  # always "activity" — kept for frontend compatibility
    id: int
    name: str
    unit: str
    yearly_goal: float
    done: float
    days_elapsed: int
    year: int
    parent_habit_id: int | None = None
