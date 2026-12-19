"""Chat: /api/chat. For now one endpoint, to ask a question and get the whole answer at once.

It is temporary. Answers will stream as they're written (CHT-04, ADR-008), and belong to saved
conversations (HIS-01); this endpoint then gives way to the conversation endpoints.
"""

from fastapi import APIRouter

from app.core.database import DbSession
from app.core.errors import error_responses
from app.modules.auth.dependencies import CurrentUser
from app.modules.chat import service
from app.modules.chat.ollama import Llm
from app.modules.chat.schemas import AnswerDetails, PassageDetails, Question

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/ask", responses=error_responses(401, 403, 422, 503))
async def ask(body: Question, user: CurrentUser, db: DbSession, llm: Llm) -> AnswerDetails:
    """Answers a question from the documents in your library (CHT-01 to CHT-03, CHT-06).

    Takes 15 to 30 seconds, and about 20 seconds more for the first question after the API starts, while
    it loads the embedding model. When nothing relevant is found, the answer is "I couldn't find this in
    your documents." Errors: 503 `service_unavailable` when Ollama isn't running or fails.
    """
    answer = await service.answer_question(db, user, body.question, llm)
    return AnswerDetails(
        answer=answer.text,
        passages=[
            PassageDetails(
                number=number,
                document_id=passage.document_id,
                document_name=passage.document_name,
                page_number=passage.page_number,
                content=passage.content,
                similarity=passage.similarity,
            )
            for number, passage in enumerate(answer.passages, start=1)
        ],
    )
