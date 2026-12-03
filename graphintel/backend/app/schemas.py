from pydantic import BaseModel, EmailStr, Field
from typing import Literal

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)

class WorkspaceResponse(BaseModel):
    id: str
    name: str

class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=8000)
    top_k: int = Field(default=6, ge=1, le=20)
    conversation_id: str | None = None

class Citation(BaseModel):
    document_id: str
    filename: str
    page_number: int
    chunk_id: str
    quote: str

class ChatResponse(BaseModel):
    answer: str
    strategy: list[str]
    citations: list[Citation]
    evidence_quality: Literal["supported", "partially_supported", "insufficient_evidence"]
