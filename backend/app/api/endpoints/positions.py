import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.models.department import Department
from app.models.position import Position
from app.models.position_skill import PositionSkill
from app.schemas.position import (
    OccupationOption,
    OccupationUpdate,
    PositionSoftSkill,
    PositionSoftSkills,
    PositionCreate,
    PositionUpdate,
    PositionResponse,
)
from app.crud.position import (
    get_position,
    get_positions,
    update_position,
    delete_position,
    get_position_count,
    create_position,
)

from app.auth.dependencies import get_current_hr
from app.services.occupation_service import (
    ensure_occupation,
    is_occupation,
    occupation_title,
    required_soft_levels,
    soft_skill_demand,
)
from app.services.translation_service import Language, get_language, localize
from app.soft_skills.constructs import CONSTRUCTS
from app.soft_skills.required_levels import load_onet_levels


logger = logging.getLogger(__name__)


router = APIRouter(
    dependencies=[Depends(get_current_hr)]
)


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _generate_skills_background(position_id: int, db: Session, replace_ai: bool = False) -> None:
    """
    Called as a background task after a position is created or its title
    changes.  Generates PositionSkill records via ESCO + Gemini.
    Errors are logged but not re-raised so they don't affect the HTTP response.
    """
    try:
        from app.services.position_skill_service import PositionSkillService
        PositionSkillService().generate_position_skills(
            db=db,
            position_id=position_id,
            replace_ai=replace_ai,
        )
    except Exception:
        db.rollback()
        logger.exception(
            "Background skill generation failed for position_id=%s",
            position_id,
        )


def _should_regenerate_skills(db: Session, position_id: int) -> bool:
    """
    After a title change: skills the AI chose for the old title are replaced,
    and a position without skills gets some. A position whose skills all come
    from HR or a template keeps exactly those.
    """
    sources = {
        source
        for (source,) in db.query(PositionSkill.source).filter(PositionSkill.position_id == position_id)
    }
    return not sources or "ai" in sources


# ─── Routes ───────────────────────────────────────────────────────────────────

@router.post("/", response_model=PositionResponse, status_code=201)
def create_position_route(
    position: PositionCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    # A department is optional; when given, it must exist
    if position.department_id is not None:
        department = db.get(Department, position.department_id)
        if not department:
            raise HTTPException(
                status_code=404,
                detail="Department not found",
            )

    db_position = create_position(
        db=db,
        position=position,
    )

    # Auto-generate position skills in the background
    background_tasks.add_task(
        _generate_skills_background,
        position_id=db_position.id,
        db=db,
    )

    return db_position


@router.get("/count")
def position_count_route(db: Session = Depends(get_db)):
    return {"count": get_position_count(db)}


@router.get("/occupations", response_model=list[OccupationOption])
def get_occupations_route(db: Session = Depends(get_db), language: Language = Depends(get_language)):
    """All O*NET occupations HR can choose from."""
    occupations = load_onet_levels()["occupations"].items()
    options = [OccupationOption(code=code, title=o["title"]) for code, o in occupations]
    return sorted(localize(db, options, language), key=lambda o: o.title)


def _soft_skills(position: Position) -> PositionSoftSkills:
    title = occupation_title(position)
    if title is None:
        return PositionSoftSkills()
    demand = soft_skill_demand(position)
    levels = required_soft_levels(position)
    return PositionSoftSkills(
        occupation=OccupationOption(code=position.onet_code, title=title),
        source=position.onet_source,
        skills=[
            PositionSoftSkill(name=CONSTRUCTS[c].name, required_level=levels[c].level)
            for c in sorted(levels, key=lambda c: -demand.get(c, 0))
        ],
    )


@router.get("/{position_id}/soft-skills", response_model=PositionSoftSkills)
def get_position_soft_skills_route(
    position_id: int,
    db: Session = Depends(get_db),
    language: Language = Depends(get_language),
):
    position = get_position(db, position_id)
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")
    ensure_occupation(db, position)
    return localize(db, _soft_skills(position), language)


@router.put("/{position_id}/occupation", response_model=PositionSoftSkills)
def set_occupation_route(
    position_id: int,
    body: OccupationUpdate,
    db: Session = Depends(get_db),
    language: Language = Depends(get_language),
):
    position = get_position(db, position_id)
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")
    if not is_occupation(body.onet_code):
        raise HTTPException(status_code=422, detail="Unknown occupation.")
    position.onet_code, position.onet_source = body.onet_code, "manual"
    db.commit()
    return localize(db, _soft_skills(position), language)


@router.get("/", response_model=list[PositionResponse])
def get_positions_route(db: Session = Depends(get_db)):
    return get_positions(db)


@router.get("/{position_id}", response_model=PositionResponse)
def get_position_route(position_id: int, db: Session = Depends(get_db)):
    position = get_position(db, position_id)
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")
    return position


@router.put("/{position_id}", response_model=PositionResponse)
def update_position_route(
    position_id: int,
    position: PositionUpdate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    # Check that position exists first
    db_position = get_position(db, position_id)
    if not db_position:
        raise HTTPException(status_code=404, detail="Position not found")

    # If updating department_id, check it exists
    if position.department_id is not None:
        department = db.get(Department, position.department_id)
        if not department:
            raise HTTPException(status_code=404, detail="Department not found")

    # Detect title change
    old_title = db_position.title
    new_title = position.title if position.title is not None else old_title
    title_changed = new_title.strip().lower() != old_title.strip().lower()

    updated = update_position(db, position_id, position)

    if title_changed and _should_regenerate_skills(db, position_id):
        # In the background; the current skills stay until the new ones are ready
        background_tasks.add_task(
            _generate_skills_background,
            position_id=position_id,
            db=db,
            replace_ai=True,
        )

    return updated


@router.delete("/{position_id}")
def delete_position_route(position_id: int, db: Session = Depends(get_db)):
    position = get_position(db, position_id)
    if not position:
        raise HTTPException(status_code=404, detail="Position not found")

    if position.employees:
        raise HTTPException(status_code=400, detail="Position has employees.")

    # PositionSkill rows are removed by CASCADE; Skill rows are kept
    delete_position(db, position_id)

    return {"message": "Position deleted"}
