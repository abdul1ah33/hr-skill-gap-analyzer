"""HR: which skills the question bank covers, and checking questions written by AI."""
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_hr
from app.dependencies import get_db
from app.schemas.assessment import MissingQuestions, NewQuestion, SkillCoverage
from app.services import question_writer_service as writer
from app.services.assessment_service import AssessmentService

router = APIRouter(dependencies=[Depends(get_current_hr)])

service = AssessmentService()


class WriteQuestionsRequest(BaseModel):
    # Also throw away the new questions that wait for approval
    replace: bool = False


@router.get("/skills", response_model=list[SkillCoverage], summary="Question bank coverage per skill")
def question_bank_coverage(db: Session = Depends(get_db)):
    return service.coverage(db)


@router.get("/missing", response_model=list[MissingQuestions], summary="Skills that can't be tested yet, and why")
def missing_questions(db: Session = Depends(get_db)):
    return writer.list_missing(db)


@router.post(
    "/skills/{skill_id}/write", status_code=status.HTTP_202_ACCEPTED,
    summary="Let AI write questions for a skill in the background",
)
def write_questions(skill_id: int, body: WriteQuestionsRequest, db: Session = Depends(get_db)):
    writer.request_questions(db, skill_id, replace=body.replace)
    return {"status": "waiting"}


@router.get(
    "/skills/{skill_id}/new-questions", response_model=list[NewQuestion],
    summary="Questions waiting for HR's approval, with the right answers",
)
def new_questions(skill_id: int, db: Session = Depends(get_db)):
    return writer.review_questions(db, skill_id)


@router.post("/skills/{skill_id}/approve", summary="Use the new questions in tests")
def approve_questions(skill_id: int, db: Session = Depends(get_db)):
    return {"approved": writer.approve_questions(db, skill_id)}


@router.delete("/new-questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a new question")
def delete_new_question(question_id: int, db: Session = Depends(get_db)):
    writer.delete_new_question(db, question_id)
