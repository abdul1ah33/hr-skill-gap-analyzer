from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.dependencies import get_db
from app.models.department import Department
from app.models.position import Position
from app.models.skill import Skill
from app.services.occupation_service import occupation_titles
from app.services.translation_service import find_translations

router = APIRouter(dependencies=[Depends(get_current_user)])


@router.get("/names", response_model=dict[str, str], summary="Arabic names of skills, positions, departments and occupations")
def get_names(db: Session = Depends(get_db)):
    names = [name for (name,) in db.query(Skill.name).union(db.query(Position.title), db.query(Department.name))]
    codes = {code for (code,) in db.query(Position.onet_code).distinct() if code}
    return find_translations(db, names + occupation_titles(codes))
