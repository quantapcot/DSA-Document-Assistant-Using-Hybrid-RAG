# dsa_ai_agent/backend/app/schemas/contracts.py
from typing import Annotated, List, Literal, Optional, Dict, Any
from unicodedata import normalize
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator
from .quiz_topics import coherent_quiz_topic

# ==========================================
# 1. CONTRACT B -> C (Team B bàn giao cho Team C)
# ==========================================
class DocumentChunk(BaseModel):
    chunk_id: str = Field(..., description="Mã hash hoặc UUID duy nhất của đoạn văn")
    document_id: str = Field(..., description="ID tài liệu DSA (vd: 'slide_chuong_4_tree')")
    filename: str = Field(..., description="Tên file PDF gốc")
    page: int = Field(..., description="Số trang tương ứng trong slide")
    section: Optional[str] = Field(None, description="Tên tiêu đề mục (vd: '4.2 Cây AVL')")
    text: str = Field(..., description="Nội dung văn bản đã làm sạch")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadata bổ sung")

# ==========================================
# 2. CONTRACT C -> A (Team C trả về cho Team A qua API)
# ==========================================
class Citation(BaseModel):
    filename: str = Field(..., description="Tên file slide DSA làm căn cứ")
    page: Optional[int] = Field(None, description="Số trang trong slide (None nếu tài liệu Markdown không phân trang)")
    section: Optional[str] = Field(None, description="Tên tiêu đề mục trong slide")
    snippet: str = Field(..., description="Trích đoạn văn bản dùng làm bằng chứng")
    label: int | None = None

class RAGResponse(BaseModel):
    query: str = Field(..., description="Câu hỏi đầu vào gốc của sinh viên")
    answer: str = Field(..., description="Câu trả lời tổng hợp từ RAG Agent")
    citations: List[Citation] = Field(default_factory=list, description="Danh sách trích dẫn nguồn gốc")
    confidence_score: float = Field(..., description="Độ tin cậy của câu trả lời (0.0 đến 1.0)")
    is_safe: bool = Field(True, description="Cờ đánh giá an toàn từ Guardrail")
    generation_mode: str | None = None
    generation_error: str | None = None
    resolved_query: Optional[str] = Field(None, description="Truy vấn đã phân giải ngữ cảnh dùng cho truy xuất (nếu khác câu hỏi gốc)")
    query_type: Optional[str] = Field(None, description="Phân loại truy vấn hội thoại (State 8.2)")
    retrieval_action: Optional[str] = Field(None, description="Chiến lược truy xuất thích ứng: none | reuse | hybrid_merge | retrieve")
    evidence_reused: bool = Field(False, description="True khi lượt trả lời tái sử dụng bằng chứng đã xác minh cùng scope_fingerprint")

class ChatTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


# Schema cho Request đầu vào của API Chat
class ChatRequest(BaseModel):
    query: str = Field(
        ...,
        max_length=2000,
        description="Câu hỏi DSA của sinh viên",
        json_schema_extra={"example": "Cây AVL là gì và độ phức tạp tìm kiếm là bao nhiêu?"}
    )
    workspace_id: Optional[str] = Field(None, description="Mã workspace của người dùng (tùy chọn)")
    corpus_id: Optional[str] = Field(None, description="Mã corpus cần tìm kiếm (tùy chọn)")
    conversation_id: Optional[str] = Field(
        None,
        max_length=128,
        description="Mã định danh cuộc hội thoại cô lập trong phạm vi workspace/corpus hiện tại (State 8.2)",
    )
    history: List[ChatTurn] = Field(
        default_factory=list,
        max_length=12,
        description="Lịch sử hội thoại gần nhất (tùy chọn, chỉ dùng để phân giải câu hỏi nối tiếp, không phải bằng chứng tài liệu)",
    )


SourceLabel = Annotated[int, Field(strict=True, ge=1)]
MAX_QUIZ_QUESTIONS = 5
QuizGenerationMode = Literal["topic_based", "document_grounded"]
QuizQuestionSource = Literal["solver_verified", "ai_generated", "document_grounded"]


def validate_quiz_topic_value(value: str) -> str:
    """Shared single-topic validator used by both Guest and Account Quiz endpoints."""
    topic = " ".join(normalize("NFKC", value).split())
    if not topic:
        raise ValueError("Chủ đề không được để trống.")
    if len(topic) > 150:
        raise ValueError("Chủ đề không được vượt quá 150 ký tự.")
    if not coherent_quiz_topic(topic):
        raise ValueError(
            "Mỗi bài Quiz chỉ nhận một chủ đề hoặc nhóm kiến thức liên quan. "
            "Các mục liệt kê phải được nhận diện và thuộc cùng một nhóm."
        )
    return topic


class QuizRequest(BaseModel):
    topic: str = Field(validation_alias=AliasChoices("topic", "query"))
    num_questions: int = Field(5, ge=1, le=MAX_QUIZ_QUESTIONS)
    workspace_id: str | None = None
    corpus_id: str | None = None
    quiz_generation_mode: QuizGenerationMode | None = None
    allow_out_of_scope: bool = False
    recent_stems: list[Annotated[str, Field(max_length=240)]] = Field(default_factory=list, max_length=15)

    @field_validator("topic")
    @classmethod
    def single_topic(cls, value: str) -> str:
        return validate_quiz_topic_value(value)


class QuizContent(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1)
    options: list[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3, strict=True)
    explanation: str = Field(min_length=1)
    sources: list[SourceLabel] = Field(default_factory=list, max_length=3)


class QuizQuestion(QuizContent):
    topic: str = Field(min_length=1, max_length=150)
    evidence: list[Citation] = Field(default_factory=list)
    question_source: QuizQuestionSource = "ai_generated"
    question_type: Optional[str] = None
    cognitive_level: Optional[str] = None


class QuizResponse(RAGResponse):
    questions: list[QuizQuestion] = Field(default_factory=list)
    requested_count: int = 0
    generated_count: int = 0
    quiz_generation_mode: QuizGenerationMode = "topic_based"
    resolved_topic: Optional[str] = None
    topic_scope_status: Optional[str] = None
    warnings: list[str] = Field(default_factory=list)


class RoadmapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    topic: str = Field(min_length=1, max_length=150)
    workspace_id: str | None = None
    corpus_id: str | None = None


class SessionResponse(BaseModel):
    token: str
    workspace_id: str
    corpus_id: str
    expires_at: float


class RoadmapContent(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    objective: str = Field(min_length=1, max_length=300)
    key_knowledge: list[Annotated[str, Field(min_length=1, max_length=300)]] = Field(min_length=1, max_length=5)
    sources: list[SourceLabel] = Field(min_length=1, max_length=2)
    support_quote: str = Field(min_length=20, max_length=500)


class RoadmapItem(RoadmapContent):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1, max_length=150)
    prerequisites: list[str] = Field(default_factory=list)


class RoadmapResponse(RAGResponse):
    items: list[RoadmapItem] = Field(default_factory=list)
    uncovered_topics: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


# ==========================================
# 2B. STATE 3 SHARED CONCEPT INVENTORY, STUDY TOPICS & QUIZ BLUEPRINT CONTRACTS
# ==========================================
class ConceptSource(BaseModel):
    chunk_id: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    page: int = Field(ge=1)
    section: Optional[str] = None
    snippet: str = Field(default="", max_length=320)


class ConceptRecord(BaseModel):
    canonical_id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=150)
    aliases: list[str] = Field(default_factory=list)
    category: Optional[str] = None
    workspace_id: str = Field(min_length=1)
    corpus_id: str = Field(min_length=1)
    document_id: Optional[str] = None
    filename: Optional[str] = None
    sources: list[ConceptSource] = Field(default_factory=list)
    evidence_status: Literal["supported", "mentioned_only", "uncertain"] = "uncertain"
    extraction_method: Literal["heading", "toc", "rule", "semantic", "hybrid"] = "rule"
    fingerprint: str = Field(min_length=1)


class StudyTopicsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    topic_filter: Optional[str] = Field(None, max_length=150)
    workspace_id: Optional[str] = None
    corpus_id: Optional[str] = None
    include_mentioned_only: bool = True


class StudyTopicsResponse(BaseModel):
    workspace_id: str
    corpus_id: str
    topic_filter: Optional[str] = None
    topics: list[ConceptRecord] = Field(default_factory=list)
    total: int = 0
    supported_count: int = 0
    mentioned_only_count: int = 0
    uncertain_count: int = 0
    warnings: list[str] = Field(default_factory=list)
    extraction_version: str = "state3-v1"
    llm_calls: int = 0
    cache_hit: bool = False


class QuestionBlueprint(BaseModel):
    slot: int = Field(strict=True, ge=1, le=5)
    concept_id: str = Field(min_length=1)
    concept_name: str = Field(min_length=1, max_length=150)
    dsa_attribute: Literal[
        "definition",
        "complexity",
        "trace",
        "edge_case",
        "comparison",
        "code_trace",
        "bug_detection",
        "ds_selection",
        "application",
    ]
    cognitive_level: Literal["recall", "understand", "apply", "analyze"]
    objective: str = Field(min_length=1, max_length=240)
    source_labels: list[SourceLabel] = Field(default_factory=list, max_length=3)
    solver_kind: Optional[str] = None

# ==========================================
# 3. CONTRACT D -> A/C (Team D gán nhãn Guardrail & Safety)
# ==========================================
class GuardrailResult(BaseModel):
    is_safe: bool = Field(..., description="Trạng thái an toàn của câu hỏi")
    risk_category: Optional[str] = Field(None, description="Loại rủi ro: 'prompt_injection', 'unsafe_content'")
    refusal_message: Optional[str] = Field(None, description="Thông điệp từ chối nếu không an toàn")
