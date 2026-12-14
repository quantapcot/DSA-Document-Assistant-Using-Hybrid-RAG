"""Real-stack Pre-Integration E2E Backend runner (Real PG16 + Real Qdrant v1.20.3 + Mocked LLM, 0 live calls)."""
from __future__ import annotations

import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

# C70: Unconditionally forbid live Groq calls even when local .env defines GROQ_API_KEY*
for _k in ("GROQ_API_KEY", "GROQ_API_KEY_CHAT", "GROQ_API_KEY_QUIZ", "GROQ_API_KEY_ROADMAP", "GROQ_API_KEY_TUTOR"):
    os.environ[_k] = ""
os.environ.setdefault("ENV", "test")

from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session
import uvicorn

from app.auth.config import AuthSettings
from app.auth.database import auth_engine
from app.auth.models import AccountStatus, Role, User
from app.auth.security import hash_password
from app.learning.schema import upgrade_learning_schema
from app.practice.models import Problem, ProblemVersion, TestCase, Topic, VersionLanguage, VersionTopic
from app.schemas.contracts import Citation, QuizQuestion, QuizResponse, RAGResponse, RoadmapItem, RoadmapResponse


def _bootstrap_db(db_url: str) -> None:
    cfg = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    engine = auth_engine(db_url)
    try:
        with engine.begin() as conn:
            cfg.attributes["connection"] = conn
            command.upgrade(cfg, "head")
        upgrade_learning_schema(engine)
        with Session(engine) as db:
            for email in ("alice_e2e@example.com", "bob_e2e@example.com"):
                exists = db.query(User).filter(User.email == email).first()
                if not exists:
                    db.add(
                        User(
                            id=uuid4(),
                            email=email,
                            password_hash=hash_password("PreIntPass#2026!"),
                            role=Role.USER,
                            status=AccountStatus.ACTIVE,
                            verified_at=datetime.now(UTC),
                        )
                    )
            # Seed 1 synthetic published problem for Pre-Judge Coding Workspace + AI Code Tutor E2E
            existing_problem = db.query(Problem).filter(Problem.slug == "two-sum-e2e").first()
            if not existing_problem:
                topic = db.query(Topic).filter(Topic.slug == "arrays").first()
                if not topic:
                    topic = Topic(id=uuid4(), slug="arrays", label="Mảng & Chuỗi")
                    db.add(topic)
                    db.flush()
                prob_id = uuid4()
                ver_id = uuid4()
                prob = Problem(id=prob_id, slug="two-sum-e2e", published_version_id=None)
                db.add(prob)
                db.flush()
                ver = ProblemVersion(
                    id=ver_id,
                    problem_id=prob_id,
                    version=1,
                    title="Two Sum (E2E Synthetic)",
                    difficulty="easy",
                    description_md="Cho mảng số nguyên `nums` và số nguyên `target`. Tìm hai chỉ số có tổng bằng `target`.",
                    input_md="Dòng 1: `n target`. Dòng 2: `n` số nguyên.",
                    output_md="Hai chỉ số 0-based.",
                    constraints_md="$2 \\le n \\le 10^5$",
                    checker="tokens",
                    cpu_limit_ms=1000,
                    memory_limit_kib=262144,
                    published_at=None,
                )
                db.add(ver)
                db.flush()
                db.add(VersionTopic(version_id=ver_id, topic_id=topic.id))
                db.add(
                    VersionLanguage(
                        version_id=ver_id,
                        language="cpp17",
                        starter_source="#include <iostream>\nusing namespace std;\nint main() {\n    // TODO: solve two sum\n    return 0;\n}\n",
                        reference_source="#include <iostream>\nint main() { return 0; }\n",
                    )
                )
                db.add(
                    VersionLanguage(
                        version_id=ver_id,
                        language="python3",
                        starter_source="def solve():\n    pass\n",
                        reference_source="print('0 1')\n",
                    )
                )
                db.add(
                    TestCase(
                        version_id=ver_id,
                        visibility="public",
                        position=1,
                        stdin="4 9\n2 7 11 15\n",
                        expected_stdout="0 1\n",
                        explanation_md="nums[0] + nums[1] = 2 + 7 = 9.",
                    )
                )
                db.add(
                    TestCase(
                        version_id=ver_id,
                        visibility="hidden",
                        position=1,
                        stdin="2 6\n3 3\n",
                        expected_stdout="0 1\n",
                        explanation_md=None,
                    )
                )
                db.flush()
                ver.published_at = datetime.now(UTC)
                db.flush()
                prob.published_version_id = ver_id
            db.commit()
    finally:
        engine.dispose()


def _install_mocked_llm() -> None:
    """Replace LLM generation functions and hard-block _call_groq (C70: 0 live calls even with .env key)."""
    import app.api.routes.chat as chat_route
    import app.api.routes.learning as learning_route
    import app.api.routes.quiz as quiz_route
    import app.api.routes.revision as revision_route
    import app.api.routes.tutor as tutor_route
    import app.core.config as cfg_mod
    import app.generation.llm_client as llm_client
    import json

    cfg_mod.settings.GROQ_API_KEY = ""
    cfg_mod.settings.GROQ_API_KEY_CHAT = None
    cfg_mod.settings.GROQ_API_KEY_QUIZ = None
    cfg_mod.settings.GROQ_API_KEY_ROADMAP = None
    cfg_mod.settings.GROQ_API_KEY_TUTOR = None

    def _forbid_live_groq(*_args, **_kwargs):
        raise RuntimeError("Live Groq provider calls are strictly blocked in pre-integration E2E runner.")

    llm_client._call_groq = _forbid_live_groq

    def _mock_chat(query, evidence, intent=None, *, coverage=None, **_kwargs):
        cits = [
            Citation(
                label=1,
                filename=getattr(evidence[0], "filename", None) or "avl_notes.md",
                page=None,
                section="AVL Tree",
                snippet="AVL tree maintains balance factor in {-1, 0, 1} with O(log n) search.",
            )
        ] if evidence else []
        return RAGResponse(
            query=query,
            answer="Cây AVL luôn cân bằng chiều cao nên độ phức tạp tìm kiếm là O(log n) [1].",
            citations=cits,
            confidence_score=0.92,
            is_safe=True,
            generation_mode="llm",
            generation_error=None,
        )

    def _mock_quiz(topic, evidence, *, num_questions=3, workspace_empty=False, concept_names=None):
        count = max(1, min(int(num_questions), 5))
        questions = [
            QuizQuestion(
                topic=topic,
                question=f"[{topic}] Câu hỏi kiểm chứng #{i + 1}: Độ phức tạp tìm kiếm trên cây AVL?",
                options=["O(1)", "O(log n)", "O(n)", "O(n^2)"],
                correct_index=1,
                explanation=f"Cây AVL duy trì chiều cao O(log n) nên tìm kiếm đạt O(log n) (#{i + 1}).",
                sources=[1],
                evidence=[
                    Citation(
                        label=1,
                        filename="avl_notes.md",
                        page=None,
                        section="AVL",
                        snippet="AVL search complexity is O(log n).",
                    )
                ],
            )
            for i in range(count)
        ]
        return QuizResponse(
            query=topic,
            answer="",
            citations=[],
            confidence_score=0.95,
            is_safe=True,
            generation_mode="llm",
            generation_error=None,
            questions=questions,
            requested_count=num_questions,
            generated_count=count,
        )

    def _mock_roadmap(topic, evidence, *, workspace_empty=False, **_kwargs):
        return RoadmapResponse(
            query=topic,
            answer=f"Lộ trình ôn tập cho {topic} gồm 2 bước có thứ tự tiên quyết rõ ràng.",
            citations=[
                Citation(
                    label=1,
                    filename="avl_notes.md",
                    page=None,
                    section="Trees",
                    snippet="BST is the prerequisite for understanding AVL rotations.",
                )
            ],
            confidence_score=0.91,
            is_safe=True,
            generation_mode="llm",
            generation_error=None,
            items=[
                RoadmapItem(
                    id="bst",
                    title="Binary Search Tree",
                    objective="Nắm vững cấu trúc và phép tìm kiếm trên BST.",
                    key_knowledge=["Tính chất khóa trái < gốc < phải", "Tìm kiếm trung bình O(log n)"],
                    sources=[1],
                    support_quote="BST is the prerequisite for understanding AVL rotations.",
                    prerequisites=[],
                ),
                RoadmapItem(
                    id="avl",
                    title="AVL Tree",
                    objective="Hiểu hệ số cân bằng và các phép xoay đơn/kép.",
                    key_knowledge=["Balance factor in {-1, 0, 1}", "Single and double rotations O(1)"],
                    sources=[1],
                    support_quote="BST is the prerequisite for understanding AVL rotations.",
                    prerequisites=["bst"],
                ),
            ],
            uncovered_topics=[],
            warnings=[],
        )

    class _MockTutorLLM:
        def generate(self, system_prompt, user_prompt, *, response_format, max_tokens=700, temperature=0.2) -> str:
            return json.dumps(
                {
                    "summary": "Mã nguồn hiện tại là khung khởi tạo C++17; bạn có thể dùng bảng băm để đạt O(n).",
                    "sections": [
                        {
                            "title": "Phân tích tĩnh mã nguồn",
                            "content_md": "Hàm `main()` hiện mới trả về `0` và chưa đọc dữ liệu đầu vào.",
                            "source_basis": "ai_inferred",
                        }
                    ],
                    "diagnostics": [
                        {
                            "category": "logic",
                            "severity": "medium",
                            "line_range": [3, 6],
                            "message": "Chưa xử lý đọc đầu vào và tìm cặp phần tử.",
                            "suggestion": "Dùng unordered_map để lưu phần bù target - x trong một lượt duyệt.",
                        }
                    ],
                    "complexity": {
                        "time_complexity": "O(n)",
                        "space_complexity": "O(n)",
                        "meets_problem_limits": True,
                        "confidence": "high",
                        "reasoning": "Với n <= 10^5, thuật toán O(n) đáp ứng tốt giới hạn 1 giây.",
                    },
                    "next_steps": [
                        "Đọc n, target và mảng nums từ stdin.",
                        "Kiểm tra trường hợp hai chỉ số không trùng nhau.",
                    ],
                },
                ensure_ascii=False,
            )

    chat_route.build_chat_response = _mock_chat
    quiz_route.generate_quiz = _mock_quiz
    learning_route.generate_quiz = _mock_quiz
    revision_route.generate_roadmap = _mock_roadmap
    return _MockTutorLLM


def main() -> None:
    db_url = os.environ["AUTH_DATABASE_URL"]
    _bootstrap_db(db_url)
    mock_tutor_cls = _install_mocked_llm()

    import app.api.routes.tutor as tutor_route
    import app.main as main_mod
    main_mod.app.dependency_overrides[tutor_route.get_tutor_llm_provider] = lambda: mock_tutor_cls()
    # Skip slow 2.7GB model warmup thread during fast E2E smoke; real Qdrant + PG16 remain 100% live!
    main_mod._warmup_models = lambda _cfg: None

    port = int(os.environ.get("PORT", "18100"))
    uvicorn.run(main_mod.app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
