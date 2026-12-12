from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from vora_shared.ids import new_id
from vora_shared.models import DocumentExtraction


async def get_or_create_document_extraction(session: AsyncSession, file_hash: str) -> dict:
    """
    Checks if a DocumentExtraction exists for the given file hash.
    If it exists, returns a dict with its ID and status.
    If not, creates a new one with a 'pending' status and returns a dict with its ID and 'pending'.
    """
    doc_extraction = (
        await session.execute(select(DocumentExtraction).where(DocumentExtraction.fileHash == file_hash))
    ).scalar_one_or_none()

    if not doc_extraction:
        doc_extraction = DocumentExtraction(
            id=new_id(),
            fileHash=file_hash,
            aiExtraction={
                "status": "pending",
                "message": None,
                "timestamp": None,
                "statusHistory": None,
                "controls": None,
            },
        )
        session.add(doc_extraction)
        await session.flush()
        return {"id": str(doc_extraction.id), "status": "pending"}

    status = (
        (doc_extraction.aiExtraction or {}).get("status", "pending")
        if isinstance(doc_extraction.aiExtraction, dict)
        else "pending"
    )
    return {"id": str(doc_extraction.id), "status": status}
