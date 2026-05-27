from fastapi import FastAPI, Depends, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Text, desc
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, Session
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, date, timedelta
import os

# ── Database setup ────────────────────────────────────────────────────────────
# Railway volume은 /data 에 마운트. 로컬은 현재 디렉터리 사용.
_db_dir = os.environ.get("DB_DIR", ".")
os.makedirs(_db_dir, exist_ok=True)
SQLALCHEMY_DATABASE_URL = f"sqlite:///{_db_dir}/gym_tracker.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ── ORM Models ────────────────────────────────────────────────────────────────
class Equipment(Base):
    __tablename__ = "equipment"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    equipment_type = Column(String, default="machine")
    sort_order = Column(Integer, default=0)
    exercises = relationship("Exercise", back_populates="equipment", cascade="all, delete-orphan")


class Exercise(Base):
    __tablename__ = "exercises"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    equipment_id = Column(Integer, ForeignKey("equipment.id"))
    body_parts = Column(String, default="")
    equipment = relationship("Equipment", back_populates="exercises")
    workout_sets = relationship("WorkoutSet", back_populates="exercise")


class WorkoutSet(Base):
    __tablename__ = "workout_sets"
    id = Column(Integer, primary_key=True, index=True)
    exercise_id = Column(Integer, ForeignKey("exercises.id"))
    weight = Column(Float, nullable=True)
    reps = Column(Integer, nullable=True)
    duration_seconds = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.now)
    notes = Column(Text, default="")
    exercise = relationship("Exercise", back_populates="workout_sets")


# ── Pydantic Schemas ──────────────────────────────────────────────────────────
class EquipmentCreate(BaseModel):
    name: str
    equipment_type: str = "machine"


class ExerciseCreate(BaseModel):
    name: str
    equipment_id: int
    body_parts: str = ""


class WorkoutSetCreate(BaseModel):
    exercise_id: int
    weight: Optional[float] = None
    reps: Optional[int] = None
    duration_seconds: Optional[int] = None
    notes: str = ""


class WorkoutSetUpdate(BaseModel):
    weight: Optional[float] = None
    reps: Optional[int] = None
    duration_seconds: Optional[int] = None
    notes: Optional[str] = None


# ── DB Helpers ────────────────────────────────────────────────────────────────
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def set_to_dict(s: WorkoutSet, db: Session) -> dict:
    exercise = db.query(Exercise).filter(Exercise.id == s.exercise_id).first()
    equipment = db.query(Equipment).filter(Equipment.id == exercise.equipment_id).first() if exercise else None
    return {
        "id": s.id,
        "exercise_id": s.exercise_id,
        "exercise_name": exercise.name if exercise else "Unknown",
        "equipment_name": equipment.name if equipment else "Unknown",
        "body_parts": exercise.body_parts if exercise else "",
        "weight": s.weight,
        "reps": s.reps,
        "duration_seconds": s.duration_seconds,
        "created_at": s.created_at.isoformat(),
        "notes": s.notes,
    }


# ── Seed Data ─────────────────────────────────────────────────────────────────
def seed_data(db: Session):
    equipment_exercises = [
        ("랫풀다운 머신", "machine", [
            ("랫풀다운", "등,광배근"),
            ("리버스 그립 랫풀다운", "등,광배근,이두"),
            ("클로즈 그립 랫풀다운", "등,이두"),
        ]),
        ("케이블 머신", "cable", [
            ("케이블 크로스오버", "가슴"),
            ("케이블 로우", "등"),
            ("트라이셉스 푸시다운", "삼두"),
            ("케이블 컬", "이두"),
            ("케이블 페이스풀", "어깨,등"),
            ("케이블 레터럴 레이즈", "어깨"),
            ("케이블 체스트 플라이", "가슴"),
        ]),
        ("체스트 프레스 머신", "machine", [
            ("체스트 프레스", "가슴,삼두"),
        ]),
        ("숄더 프레스 머신", "machine", [
            ("숄더 프레스", "어깨,삼두"),
        ]),
        ("레그 프레스 머신", "machine", [
            ("레그 프레스", "하체,대퇴사두,둔근"),
        ]),
        ("레그 익스텐션 머신", "machine", [
            ("레그 익스텐션", "하체,대퇴사두"),
        ]),
        ("레그 컬 머신", "machine", [
            ("레그 컬", "하체,햄스트링"),
        ]),
        ("시티드 로우 머신", "machine", [
            ("시티드 로우", "등,광배근"),
        ]),
        ("펙 덱 플라이 머신", "machine", [
            ("펙 덱 플라이", "가슴"),
        ]),
        ("스미스 머신", "barbell", [
            ("스쿼트", "하체,대퇴사두,둔근"),
            ("벤치프레스", "가슴,삼두"),
            ("바벨 로우", "등"),
            ("데드리프트", "등,하체"),
        ]),
        ("덤벨 구역", "dumbbell", [
            ("덤벨 컬", "이두"),
            ("덤벨 프레스", "가슴"),
            ("덤벨 로우", "등"),
            ("덤벨 숄더 프레스", "어깨"),
            ("덤벨 레터럴 레이즈", "어깨"),
            ("덤벨 트라이셉스 익스텐션", "삼두"),
        ]),
        ("트레드밀", "cardio", [
            ("런닝", "유산소"),
            ("인터벌 런닝", "유산소"),
            ("워킹", "유산소"),
        ]),
        ("바이크", "cardio", [
            ("사이클링", "유산소,하체"),
        ]),
    ]

    for order, (name, eq_type, exercises) in enumerate(equipment_exercises):
        equipment = Equipment(name=name, equipment_type=eq_type, sort_order=order)
        db.add(equipment)
        db.flush()
        for ex_name, body_parts in exercises:
            db.add(Exercise(name=ex_name, equipment_id=equipment.id, body_parts=body_parts))
    db.commit()


def init_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(Equipment).count() == 0:
            seed_data(db)
    finally:
        db.close()


# ── FastAPI App ───────────────────────────────────────────────────────────────
app = FastAPI(title="GymLog")
os.makedirs("static", exist_ok=True)


@app.on_event("startup")
async def startup_event():
    init_db()


# Equipment
@app.get("/api/equipment")
def get_equipment(db: Session = Depends(get_db)):
    rows = db.query(Equipment).order_by(Equipment.sort_order, Equipment.id).all()
    return [{"id": e.id, "name": e.name, "type": e.equipment_type} for e in rows]


@app.post("/api/equipment")
def create_equipment(data: EquipmentCreate, db: Session = Depends(get_db)):
    eq = Equipment(name=data.name, equipment_type=data.equipment_type)
    db.add(eq)
    db.commit()
    db.refresh(eq)
    return {"id": eq.id, "name": eq.name, "type": eq.equipment_type}


@app.delete("/api/equipment/{equipment_id}")
def delete_equipment(equipment_id: int, db: Session = Depends(get_db)):
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(eq)
    db.commit()
    return {"ok": True}


# Exercises
@app.get("/api/equipment/{equipment_id}/exercises")
def get_exercises(equipment_id: int, db: Session = Depends(get_db)):
    rows = db.query(Exercise).filter(Exercise.equipment_id == equipment_id).all()
    return [{"id": e.id, "name": e.name, "body_parts": e.body_parts, "equipment_id": e.equipment_id} for e in rows]


@app.post("/api/exercises")
def create_exercise(data: ExerciseCreate, db: Session = Depends(get_db)):
    ex = Exercise(name=data.name, equipment_id=data.equipment_id, body_parts=data.body_parts)
    db.add(ex)
    db.commit()
    db.refresh(ex)
    return {"id": ex.id, "name": ex.name, "body_parts": ex.body_parts}


@app.delete("/api/exercises/{exercise_id}")
def delete_exercise(exercise_id: int, db: Session = Depends(get_db)):
    ex = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(ex)
    db.commit()
    return {"ok": True}


# Exercise history (for weight/reps suggestions)
@app.get("/api/exercises/{exercise_id}/history")
def get_exercise_history(exercise_id: int, db: Session = Depends(get_db)):
    sets = (
        db.query(WorkoutSet)
        .filter(WorkoutSet.exercise_id == exercise_id)
        .order_by(desc(WorkoutSet.created_at))
        .limit(30)
        .all()
    )
    seen_w, seen_r = set(), set()
    last_weights, last_reps = [], []
    for s in sets:
        if s.weight is not None and s.weight not in seen_w:
            seen_w.add(s.weight)
            last_weights.append(s.weight)
        if s.reps is not None and s.reps not in seen_r:
            seen_r.add(s.reps)
            last_reps.append(s.reps)

    return {
        "last_weights": sorted(last_weights[:6]),
        "last_reps": sorted(last_reps[:6]),
        "recent_sets": [
            {"weight": s.weight, "reps": s.reps, "created_at": s.created_at.isoformat()}
            for s in sets[:5]
        ],
    }


# Workout sets
@app.get("/api/sets/today")
def get_today_sets(db: Session = Depends(get_db)):
    today = date.today()
    sets = (
        db.query(WorkoutSet)
        .filter(WorkoutSet.created_at >= datetime.combine(today, datetime.min.time()))
        .order_by(WorkoutSet.created_at)
        .all()
    )
    return [set_to_dict(s, db) for s in sets]


@app.post("/api/sets")
def create_set(data: WorkoutSetCreate, db: Session = Depends(get_db)):
    ws = WorkoutSet(
        exercise_id=data.exercise_id,
        weight=data.weight,
        reps=data.reps,
        duration_seconds=data.duration_seconds,
        notes=data.notes,
        created_at=datetime.now(),
    )
    db.add(ws)
    db.commit()
    db.refresh(ws)
    return set_to_dict(ws, db)


@app.put("/api/sets/{set_id}")
def update_set(set_id: int, data: WorkoutSetUpdate, db: Session = Depends(get_db)):
    ws = db.query(WorkoutSet).filter(WorkoutSet.id == set_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Not found")
    if data.weight is not None:
        ws.weight = data.weight
    if data.reps is not None:
        ws.reps = data.reps
    if data.duration_seconds is not None:
        ws.duration_seconds = data.duration_seconds
    if data.notes is not None:
        ws.notes = data.notes
    db.commit()
    return {"ok": True}


@app.delete("/api/sets/{set_id}")
def delete_set(set_id: int, db: Session = Depends(get_db)):
    ws = db.query(WorkoutSet).filter(WorkoutSet.id == set_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(ws)
    db.commit()
    return {"ok": True}


@app.get("/api/history")
def get_history(days: int = 30, db: Session = Depends(get_db)):
    from_date = datetime.now() - timedelta(days=days)
    sets = (
        db.query(WorkoutSet)
        .filter(WorkoutSet.created_at >= from_date)
        .order_by(desc(WorkoutSet.created_at))
        .all()
    )
    history: dict = {}
    for s in sets:
        d = set_to_dict(s, db)
        key = s.created_at.strftime("%Y-%m-%d")
        history.setdefault(key, []).append(d)
    return history


# Serve SPA
@app.get("/")
async def serve_frontend():
    return FileResponse("static/index.html")


app.mount("/static", StaticFiles(directory="static"), name="static")


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    reload = os.environ.get("RAILWAY_ENVIRONMENT") is None
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=reload)
