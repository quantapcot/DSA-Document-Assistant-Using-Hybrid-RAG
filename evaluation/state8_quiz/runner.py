"""State 8.4 reproducible Quiz benchmark runner (Offline deterministic + small live Groq comparison).

Compares:
  A. Document-grounded Quiz (`document_grounded`)
  B. Topic-based Quiz (`topic_based`, State 8.4 default)

Strictly separates logical LLM calls vs actual provider attempts/retries, computes
question diversity, cross-attempt duplication, deterministic validation signals,
token usage, and latency. Keeps `human_verified = false` unless real human review is added.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from time import monotonic
from typing import Any
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.core.telemetry import StudyMetrics, study_metrics  # noqa: E402
from app.generation import quiz_generator  # noqa: E402
from app.orchestration.study_evidence import normalized_text  # noqa: E402

SCENARIOS_PATH = Path(__file__).resolve().parent / "scenarios.json"
RESULTS_DIR = Path(__file__).resolve().parent / "results"

_PYTHON_FENCE_RE = re.compile(r"```(?:python|py)\s*\n(.*?)```", re.S | re.I)
_LETTER_REF_RE = re.compile(r"(?:đáp án|phương án|lựa chọn)\s+([ABCD])\b", re.I)


def synthetic_evidence_for_topic(topic: str) -> list[dict[str, Any]]:
    """Deterministic DSA study passages representing uploaded workspace documents for offline runs."""
    t = topic.lower()
    bank: dict[str, list[str]] = {
        "binary search tree": [
            "Binary Search Tree (BST) là cây nhị phân mà mọi nút trong cây con trái có khóa nhỏ hơn nút gốc và mọi nút trong cây con phải có khóa lớn hơn nút gốc. Duyệt Inorder (LNR) cho ra dãy khóa tăng dần. Chèn, tìm kiếm và xóa mất O(h) thời gian với h là chiều cao cây; trung bình O(log n) và xấu nhất O(n) khi cây suy biến.",
            "Thao tác duyệt Preorder (NLR), Inorder (LNR) và Postorder (LRN) có độ phức tạp thời gian O(n) và không gian ngăn xếp đệ quy O(h). Khi xóa nút có 2 con trong BST, ta thay bằng nút kế tiếp Inorder (inorder successor) hoặc nút liền trước Inorder.",
            "So với mảng đã sắp xếp, BST cho phép chèn và xóa động hiệu quả hơn O(n) nếu cây cân bằng, nhưng nếu chèn dãy khóa đã sắp xếp tăng dần mà không cân bằng lại thì cây suy biến thành danh sách liên kết với chiều cao n-1.",
        ],
        "hash table": [
            "Hash Table (Bảng băm) ánh xạ khóa k vào chỉ số thùng bằng hàm băm h(k) = k mod m. Với hàm băm đều và hệ số tải alpha = n/m được giữ hằng số, thời gian trung bình cho tìm kiếm, chèn và xóa là O(1), trong khi trường hợp xấu nhất khi mọi khóa đụng độ cùng một ô là O(n).",
            "Xử lý đụng độ (collision resolution) gồm Hai phương pháp chính: Chaining (nối kết danh sách liên kết tại mỗi ô) và Open Addressing như Linear Probing (dò tuyến tính h(k, i) = (h(k) + i) mod m). Linear Probing dễ gặp hiện tượng cụm sơ cấp (primary clustering) khi hệ số tải tăng cao.",
            "Khi xóa phần tử trong bảng băm dùng Open Addressing / Linear Probing, không thể đặt ô về trống hoàn toàn vì sẽ làm đứt chuỗi dò tìm các khóa sau đó; cần dùng dấu xóa (tombstone/deleted marker).",
        ],
        "dijkstra": [
            "Thuật toán Dijkstra tìm đường đi ngắn nhất từ một đỉnh nguồn tới mọi đỉnh còn lại trên đồ thị có hướng hoặc vô hướng với trọng số cạnh không âm (w >= 0). Sử dụng Min-Heap / Priority Queue với danh sách kề, độ phức tạp thời gian là O((V + E) log V).",
            "Dijkstra hoạt động theo chiến lược tham lam (greedy): ở mỗi bước chọn đỉnh u chưa cố định có khoảng cách tạm d[u] nhỏ nhất và thực hiện thao tác giãn cạnh (relax) d[v] = min(d[v], d[u] + w(u, v)).",
            "Dijkstra không đảm bảo đúng khi đồ thị có cạnh trọng số âm vì giả định khoảng cách đến đỉnh đã cố định không thể giảm thêm bị vi phạm; trong trường hợp có cạnh âm cần dùng Bellman-Ford.",
        ],
        "stack": [
            "Stack (Ngăn xếp) là cấu trúc dữ liệu tuyến tính hoạt động theo nguyên tắc LIFO (Last In, First Out - vào sau ra trước). Các thao tác cơ bản push, pop và peek đều có độ phức tạp thời gian O(1) và không gian lưu trữ O(n).",
            "Stack được ứng dụng rộng rãi trong kiểm tra dấu ngoặc hợp lệ, chuyển đổi và tính toán biểu thức hậu tố (postfix), quản lý lời gọi hàm (call stack) và cài đặt thuật toán duyệt DFS không đệ quy.",
            "So với Queue hoạt động theo nguyên tắc FIFO (vào trước ra trước), Stack luôn thao tác ở cùng một đầu gọi là đỉnh (top). Nếu gọi pop trên ngăn xếp rỗng sẽ xảy ra lỗi Stack Underflow.",
        ],
        "avl": [
            "Cây AVL là cây nhị phân tìm kiếm tự cân bằng sao cho tại mọi nút, hệ số cân bằng bf = height(left) - height(right) luôn nằm trong {-1, 0, +1}. Nhờ đó chiều cao cây luôn là O(log n) và tìm kiếm, chèn, xóa có độ phức tạp xấu nhất O(log n).",
            "Khi chèn hoặc xóa làm mất cân bằng tại nút có |bf| = 2, cây AVL khôi phục cân bằng bằng 4 phép xoay: Xoay đơn Phải (LL), Xoay đơn Trái (RR), Xoay kép Trái-Phải (LR) và Xoay kép Phải-Trái (RL).",
            "So với BST thông thường không cân bằng, cây AVL tốn thêm chi phí lưu chiều cao/hệ số cân bằng và xoay nút khi cập nhật nhưng tránh được suy biến O(n).",
        ],
        "merge sort": [
            "Merge Sort (Sắp xếp trộn) là thuật toán chia để trị (Divide and Conquer): chia mảng thành hai nửa, đệ quy sắp xếp từng nửa rồi trộn (merge) hai mảng con đã sắp xếp. Phương trình truy hồi T(n) = 2T(n/2) + O(n) cho độ phức tạp thời gian O(n log n) ở mọi trường hợp (tốt nhất, trung bình, xấu nhất).",
            "Merge Sort là thuật toán sắp xếp ổn định (stable sort) vì giữ nguyên thứ tự tương đối của các phần tử bằng nhau khi trộn, nhưng cần bộ nhớ phụ O(n) cho mảng tạm (không in-place với mảng tiêu chuẩn).",
            "So với Quick Sort có trường hợp xấu nhất O(n^2) khi chọn pivot kém, Merge Sort đảm bảo cận trên O(n log n) ổn định nhưng tiêu tốn nhiều bộ nhớ phụ hơn trên mảng.",
        ],
        "bfs": [
            "BFS (Breadth-First Search - duyệt theo chiều rộng) duyệt đồ thị theo từng lớp khoảng cách tính từ đỉnh nguồn bằng cấu trúc dữ liệu Queue (hàng đợi FIFO). Với danh sách kề, độ phức tạp thời gian là O(V + E) và không gian O(V).",
            "Trên đồ thị không trọng số (unweighted graph), BFS đảm bảo tìm được đường đi ngắn nhất tính theo số cạnh ít nhất từ đỉnh nguồn tới mọi đỉnh đến được.",
            "So với DFS dùng Stack hoặc đệ quy để đi sâu từng nhánh, BFS thăm hết các đỉnh kề ở khoảng cách d trước khi sang khoảng cách d + 1, cần mảng visited để tránh lặp vô hạn khi đồ thị có chu trình.",
        ],
        "binary search": [
            "Binary Search (Tìm kiếm nhị phân) tìm kiếm giá trị mục tiêu trên mảng đã sắp xếp bằng cách so sánh với phần tử giữa mid = left + (right - left) // 2 và loại bỏ một nửa không gian tìm kiếm mỗi bước. Độ phức tạp thời gian là O(log n) và không gian phiên bản lặp là O(1).",
            "Điều kiện tiên quyết bắt buộc của Binary Search là dữ liệu đầu vào phải được sắp xếp theo thứ tự đơn điệu và hỗ trợ truy cập ngẫu nhiên O(1) như mảng (không hiệu quả trên danh sách liên kết đơn).",
            "Lỗi cài đặt phổ biến của Binary Search gồm vòng lặp vô hạn do cập nhật biên left/right sai (thiếu mid + 1 hoặc mid - 1) và tràn số nguyên khi tính (left + right) / 2 với chỉ số lớn.",
        ],
    }
    passages = bank.get(t, [])
    return [
        {
            "chunk_id": f"eval_{re.sub(r'[^a-z0-9]+', '_', t)}_{idx}",
            "document_id": f"doc_{re.sub(r'[^a-z0-9]+', '_', t)}",
            "filename": f"{re.sub(r'[^a-z0-9]+', '_', t)}_notes.pdf",
            "page": idx,
            "section": topic,
            "text": text,
            "score": 0.92 - idx * 0.03,
        }
        for idx, text in enumerate(passages, 1)
    ]


def _check_python_code_blocks(text: str) -> bool:
    for match in _PYTHON_FENCE_RE.finditer(text or ""):
        try:
            ast.parse(match.group(1))
        except SyntaxError:
            return False
    return True


def _check_explanation_consistency(q: dict[str, Any]) -> bool:
    expl = (q.get("explanation") or "").strip()
    if len(expl) < 15:
        return False
    correct_idx = q.get("correct_index")
    if not isinstance(correct_idx, int) or not (0 <= correct_idx <= 3):
        return False
    expected_letter = "ABCD"[correct_idx]
    mentioned = {m.group(1).upper() for m in _LETTER_REF_RE.finditer(expl)}
    if len(mentioned) == 1 and expected_letter not in mentioned:
        return False
    return True


def _check_distractor_quality(q: dict[str, Any]) -> dict[str, Any]:
    opts = q.get("options") or []
    if len(opts) != 4:
        return {"valid": False, "distinct": False, "length_bias": True}
    norms = [normalized_text(o) for o in opts]
    distinct = len(set(norms)) == 4 and all(bool(n) for n in norms)
    c_idx = q.get("correct_index", 0)
    c_len = len(opts[c_idx]) if isinstance(c_idx, int) and 0 <= c_idx < 4 else 0
    d_lens = [len(opts[i]) for i in range(4) if i != c_idx]
    mean_d = sum(d_lens) / max(len(d_lens), 1)
    length_bias = c_len > 90 and mean_d > 0 and (c_len / mean_d) > 2.5
    return {
        "valid": distinct and not length_bias,
        "distinct": distinct,
        "length_bias": length_bias,
    }


def compute_cross_attempt_duplication(stems_a: list[str], stems_b: list[str]) -> float:
    if not stems_a or not stems_b:
        return 0.0
    norm_a = [normalized_text(s) for s in stems_a]
    dups = 0
    for sb in stems_b:
        nb = normalized_text(sb)
        if any(SequenceMatcher(None, nb, na).ratio() >= 0.80 for na in norm_a):
            dups += 1
    return round(dups / len(stems_b), 4)


def evaluate_questions(topic: str, questions: list[dict[str, Any]], *, mode: str) -> dict[str, Any]:
    if not questions:
        return {
            "generated_count": 0,
            "structural_valid_rate": 0.0,
            "explanation_consistent_rate": 0.0,
            "distractor_valid_rate": 0.0,
            "code_syntax_valid_rate": 1.0,
            "topic_aligned_rate": 0.0,
            "question_types": {},
            "question_sources": {},
            "correct_index_distribution": {},
            "citation_present_rate": 0.0,
            "intra_quiz_duplicate_pairs": 0,
        }
    struct_ok = 0
    expl_ok = 0
    dist_ok = 0
    code_ok = 0
    topic_ok = 0
    cited = 0
    types = Counter()
    sources = Counter()
    pos_dist = Counter()
    norms = []
    for q in questions:
        opts = q.get("options") or []
        ci = q.get("correct_index")
        if isinstance(q.get("question"), str) and q["question"].strip() and len(opts) == 4 and isinstance(ci, int) and 0 <= ci <= 3:
            struct_ok += 1
            pos_dist[str(ci)] += 1
        if _check_explanation_consistency(q):
            expl_ok += 1
        if _check_distractor_quality(q)["valid"]:
            dist_ok += 1
        if _check_python_code_blocks(f"{q.get('question', '')}\n{q.get('explanation', '')}"):
            code_ok += 1
        aligned, _ = quiz_generator.check_quiz_topic_alignment(topic, q.get("question", ""))
        if aligned:
            topic_ok += 1
        if q.get("evidence") or q.get("sources"):
            cited += 1
        types[str(q.get("question_type") or "unspecified")] += 1
        sources[str(q.get("question_source") or ("document_grounded" if mode == "document_grounded" else "ai_generated"))] += 1
        norms.append(normalized_text(q.get("question", "")))

    dup_pairs = 0
    for i in range(len(norms)):
        for j in range(i + 1, len(norms)):
            if SequenceMatcher(None, norms[i], norms[j]).ratio() >= 0.80:
                dup_pairs += 1

    n = len(questions)
    return {
        "generated_count": n,
        "structural_valid_rate": round(struct_ok / n, 4),
        "explanation_consistent_rate": round(expl_ok / n, 4),
        "distractor_valid_rate": round(dist_ok / n, 4),
        "code_syntax_valid_rate": round(code_ok / n, 4),
        "topic_aligned_rate": round(topic_ok / n, 4),
        "question_types": dict(types),
        "question_sources": dict(sources),
        "correct_index_distribution": dict(sorted(pos_dist.items())),
        "citation_present_rate": round(cited / n, 4),
        "intra_quiz_duplicate_pairs": dup_pairs,
    }


def _mock_study_json_for_offline(query, evidence, instructions, *, stage=None, **kwargs):
    """Deterministic mock LLM for offline pipeline comparison (0 Groq quota consumed)."""
    # Extract requested slots from instructions
    m_slots = re.search(r"Slots:\s*(\[[0-9,\s]+\])", instructions)
    slots = json.loads(m_slots.group(1)) if m_slots else [1, 2, 3, 4, 5]
    metrics = study_metrics.get()

    if stage == "quiz.topic_risk_audit":
        if metrics:
            metrics.provider_calls += 1
            metrics.token_usage.setdefault(stage, {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})
            metrics.token_usage[stage]["prompt_tokens"] += 420
            metrics.token_usage[stage]["completion_tokens"] += 110
            metrics.token_usage[stage]["total_tokens"] += 530
        parsed = json.loads(query) if query.strip().startswith(("[", "{")) else []
        items = parsed if isinstance(parsed, list) else (parsed.get("questions") or parsed.get("items") or [])
        checks = [
            {
                "slot": int(item["slot"]),
                "answer_correct": True,
                "unique_answer": True,
                "bug_is_real": True,
                "reasoning_valid": True,
            }
            for item in items
            if isinstance(item, dict) and "slot" in item
        ]
        return {"checks": checks}

    if stage == "quiz.topic_batch":
        if metrics:
            metrics.provider_calls += 1
            metrics.token_usage.setdefault(stage, {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})
            metrics.token_usage[stage]["prompt_tokens"] += 680
            metrics.token_usage[stage]["completion_tokens"] += 260 * len(slots)
            metrics.token_usage[stage]["total_tokens"] += 680 + 260 * len(slots)
        qtypes = ["definition", "complexity", "edge_case", "comparison", "code_trace", "bug_detection", "ds_selection", "application"]
        salt = re.search(r"avoid_hash=([a-f0-9]+)", instructions)
        variant_idx = int(salt.group(1)[:4], 16) % 2 if salt else 0
        questions = []
        for idx, slot in enumerate(slots):
            qt = qtypes[(slot + len(query) + variant_idx * 3) % len(qtypes)]
            if qt == "code_trace":
                n_val = 4 + slot + variant_idx * 3
                stem = (
                    f"Cho đoạn mã Python mô phỏng thao tác trên {query}:\n"
                    f"```python\nitems = list(range({n_val}))\nitems.append({n_val * 2})\nprint(len(items))\n```\n"
                    f"Giá trị số nguyên in ra sau khi thực thi đoạn mã trên là bao nhiêu?"
                )
                opts = [str(n_val), str(n_val + 1), str(n_val + 2), "Lỗi cú pháp"]
                ci = 1
                expl = f"Danh sách khởi tạo gồm {n_val} phần tử, thêm một phần tử mới nên độ dài thành {n_val + 1}."
            elif qt == "bug_detection":
                stem = (
                    f"Khi lập trình {query} ({'phiên bản đệ quy' if variant_idx else 'phiên bản lặp'}), "
                    "sai sót logic nào sau đây thường gây lỗi tràn bộ nhớ hoặc vòng lặp vô hạn?"
                )
                opts = [
                    f"Thiếu điều kiện dừng biên khi dữ liệu rỗng hoặc không thu hẹp không gian tìm kiếm trong {query}.",
                    f"Khai báo tên hàm theo chuẩn snake_case bằng tiếng Anh.",
                    f"Viết chú thích độ phức tạp thời gian ở đầu hàm.",
                    f"Trả về kết quả dưới dạng danh sách số nguyên.",
                ]
                ci = 0
                expl = f"Bỏ qua điều kiện dừng biên hoặc không thu hẹp phạm vi xử lý là lỗi logic phổ biến của {query}."
            elif qt == "complexity":
                stem = (
                    f"Phân tích độ phức tạp tiệm cận cho {query}: "
                    f"{'trường hợp xấu nhất về bộ nhớ phụ' if variant_idx else 'chi phí thời gian thao tác cốt lõi'} phụ thuộc vào yếu tố nào?"
                )
                opts = [
                    f"Phụ thuộc trực tiếp vào kích thước đầu vào và cấu trúc tổ chức chuẩn của {query}.",
                    f"Luôn đòi hỏi bộ nhớ cố định 2 byte không đổi với mọi kích thước n.",
                    f"Luôn tăng theo hàm giai thừa O(n!) với mọi đầu vào.",
                    f"Không phụ thuộc kích thước tập dữ liệu dù n tăng lên hàng triệu phần tử.",
                ]
                ci = 0
                expl = f"Độ phức tạp của {query} được xác định bởi kích thước dữ liệu và số bước thao tác chuẩn."
            elif qt == "comparison":
                stem = (
                    f"So sánh {query} với {'mảng tĩnh không sắp xếp' if variant_idx else 'danh sách liên kết tuyến tính'}, "
                    "đánh đổi quan trọng nhất khi chọn cấu trúc/thuật toán này là gì?"
                )
                opts = [
                    f"{query} tối ưu hóa nhóm thao tác mục tiêu đổi lấy chi phí duy trì cấu trúc hoặc bộ nhớ tương ứng.",
                    f"{query} luôn đạt O(1) cho đồng thời mọi thao tác chèn, xóa, tìm và sắp xếp.",
                    f"{query} không thể biểu diễn bằng ngôn ngữ Python hay C++.",
                    f"{query} chỉ hoạt động được với dữ liệu kiểu ký tự ASCII.",
                ]
                ci = 0
                expl = f"Mỗi cấu trúc/thuật toán DSA như {query} đều có sự đánh đổi rõ ràng giữa thời gian và bộ nhớ."
            elif qt == "ds_selection":
                stem = (
                    f"Một hệ thống cần xử lý {100000 if variant_idx else 50000} yêu cầu trực tuyến liên quan tới {query}. "
                    "Vì sao kỹ sư nên chọn thiết kế dựa trên nguyên lý của cấu trúc này?"
                )
                opts = [
                    f"Vì {query} đáp ứng đúng ràng buộc độ phức tạp của tập thao tác thường xuyên nhất.",
                    f"Vì {query} tự động nén mọi tệp tin xuống 0 byte.",
                    f"Vì {query} loại bỏ hoàn toàn nhu cầu kiểm tra đầu vào biên.",
                    f"Vì {query} chỉ cần duy nhất 1 phép so sánh cho mọi tập dữ liệu bất kỳ.",
                ]
                ci = 0
                expl = f"Lựa chọn {query} xuất phát từ việc khớp giữa ràng buộc thao tác bài toán và độ phức tạp chuẩn."
            elif qt == "edge_case":
                stem = (
                    f"Xét trường hợp biên {'dữ liệu chỉ có 1 phần tử' if variant_idx else 'dữ liệu rỗng hoặc suy biến'} "
                    f"khi áp dụng {query}, phát biểu nào đúng?"
                )
                opts = [
                    f"Cần kiểm tra điều kiện biên rõ ràng trước khi truy cập phần tử hoặc gọi bước tiếp theo của {query}.",
                    f"{query} luôn tự động bỏ qua lỗi truy cập con trỏ null mà không cần kiểm tra.",
                    f"Mọi trường hợp biên đều làm tăng độ phức tạp lên O(2^n).",
                    f"Không cần xử lý dữ liệu rỗng vì kích thước đầu vào luôn lớn hơn 100.",
                ]
                ci = 0
                expl = f"Kiểm tra điều kiện biên rỗng hoặc suy biến là yêu cầu bắt buộc khi cài đặt {query}."
            elif qt == "application":
                stem = (
                    f"Trong bài toán thực tế về {'tối ưu hóa lịch trình' if variant_idx else 'quản lý truy vấn dữ liệu'}, "
                    f"ứng dụng tiêu biểu nào sau đây tận dụng đúng thế mạnh của {query}?"
                )
                opts = [
                    f"Áp dụng {query} để giải bài toán có mẫu truy cập và bất biến khớp với thiết kế của nó.",
                    f"Dùng {query} để thay thế hoàn toàn phần cứng CPU trên máy tính.",
                    f"Dùng {query} để mã hóa ảnh JPEG không cần giải thuật nén.",
                    f"Dùng {query} khi dữ liệu hoàn toàn không có quan hệ thứ tự hay khóa.",
                ]
                ci = 0
                expl = f"Ứng dụng hiệu quả {query} đòi hỏi bài toán có mẫu thao tác khớp với đặc trưng cốt lõi của nó."
            else:
                stem = (
                    f"Phát biểu nào mô tả đúng nhất {'bất biến duy trì' if variant_idx else 'định nghĩa cốt lõi'} "
                    f"của {query} trong môn Cấu trúc dữ liệu và Giải thuật?"
                )
                opts = [
                    f"{query} duy trì quy tắc tổ chức dữ liệu đặc trưng giúp bảo đảm tính đúng đắn của các thao tác chuẩn.",
                    f"{query} cho phép thay đổi ngẫu nhiên thứ tự dữ liệu mà không cần bất biến nào.",
                    f"{query} chỉ tồn tại trên lý thuyết và không thể cài đặt bằng máy tính.",
                    f"{query} bắt buộc mọi phần tử lưu trữ đều phải là số thực âm.",
                ]
                ci = 0
                expl = f"Bất biến và định nghĩa chuẩn của {query} là nền tảng đảm bảo tính đúng đắn thuật toán."
            questions.append(
                {
                    "slot": slot,
                    "question": stem,
                    "options": opts,
                    "correct_index": ci,
                    "explanation": expl,
                    "question_type": qt,
                }
            )
        return {"questions": questions}

    # Document-grounded 3-stage mock
    if metrics:
        metrics.provider_calls += 1
        st = stage or "quiz.unknown"
        metrics.token_usage.setdefault(st, {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0})
        pt = 1450 if st == "quiz.candidate" else 1100
        ct = 380 * max(1, len(slots)) if st == "quiz.candidate" else 220 * max(1, len(slots))
        metrics.token_usage[st]["prompt_tokens"] += pt
        metrics.token_usage[st]["completion_tokens"] += ct
        metrics.token_usage[st]["total_tokens"] += pt + ct

    if stage == "quiz.candidate":
        src_count = len(evidence) if isinstance(evidence, (list, dict)) else 1
        facets = [
            ("nguyên lý tổ chức dữ liệu cốt lõi", "đảm bảo tính chất tổ chức chuẩn"),
            ("độ phức tạp thời gian trung bình và xấu nhất", "phản ánh đúng cận trên tiệm cận"),
            ("điều kiện biên và trường hợp suy biến", "cần xử lý ngoại lệ rỗng hoặc lệch"),
            ("so sánh ưu nhược điểm với cấu trúc lân cận", "đánh đổi giữa thời gian và bộ nhớ"),
            ("ứng dụng tiêu biểu trong bài toán DSA", "phù hợp ràng buộc thao tác đặc thù"),
        ]
        questions = []
        for slot in slots:
            src_lbl = min(max(1, ((slot - 1) % max(src_count, 1)) + 1), max(src_count, 1))
            facet_q, facet_ans = facets[(slot - 1) % len(facets)]
            questions.append(
                {
                    "slot": slot,
                    "question": f"Khi phân tích {facet_q} của {query}, nhận định nào sau đây là chính xác?",
                    "options": [
                        f"{query} {facet_ans} đối với {facet_q}.",
                        f"{query} luôn đòi hỏi độ phức tạp mũ O(2^n) cho mọi truy vấn.",
                        f"{query} không cần bất kỳ điều kiện tiền đề hay giới hạn dữ liệu nào.",
                        f"{query} chỉ lưu được tối đa 2 phần tử cố định trong bộ nhớ.",
                    ],
                    "correct_index": 0,
                    "explanation": f"Tài liệu [{src_lbl}] mô tả rõ {facet_q} của {query}.",
                    "sources": [src_lbl],
                }
            )
        return {"questions": questions}

    if stage == "quiz.checker":
        parsed = json.loads(query) if query.strip().startswith(("[", "{")) else []
        cand_list = parsed if isinstance(parsed, list) else (parsed.get("questions") or [])
        ev_map = evidence if isinstance(evidence, dict) else dict(enumerate(evidence, 1))
        checks = []
        for item in cand_list:
            slot = int(item["slot"])
            src = (item.get("sources") or [1])[0]
            passage = (ev_map.get(src) or next(iter(ev_map.values()), {})).get("text", "")
            quote = passage[:120].strip() if len(passage) >= 24 else f"Tài liệu trình bày đầy đủ về {query} và độ phức tạp."
            checks.append(
                {
                    "slot": slot,
                    "correct_index": 0,
                    "unique_answer": True,
                    "on_topic": True,
                    "self_contained": True,
                    "vietnamese": True,
                    "source": src,
                    "quote": quote,
                }
            )
        return {"checks": checks}

    if stage == "quiz.explanation":
        parsed = json.loads(query) if query.strip().startswith("{") else {}
        cand_list = parsed.get("questions") or []
        return {
            "checks": [
                {"slot": int(item["slot"]), "supported": True, "distinct": True}
                for item in cand_list
            ]
        }

    return {}


def run_single_scenario(
    scenario: dict[str, Any],
    *,
    mode: str,
    live: bool,
    recent_stems: list[str] | None = None,
    seed: int | None = None,
) -> dict[str, Any]:
    topic = scenario["topic"]
    num_q = int(scenario["num_questions"])
    evidences = synthetic_evidence_for_topic(topic)

    metrics = StudyMetrics(audit_enabled=True, request_id=f"eval_{scenario['id']}_{mode}")
    token = study_metrics.set(metrics)
    started = monotonic()
    try:
        if mode == "document_grounded":
            if live:
                resp = quiz_generator.generate_quiz(
                    topic,
                    evidences,
                    num_questions=num_q,
                    workspace_empty=False,
                    concept_names=[topic] if evidences else None,
                )
            else:
                with patch.object(quiz_generator, "generate_study_json", side_effect=_mock_study_json_for_offline):
                    resp = quiz_generator.generate_quiz(
                        topic,
                        evidences,
                        num_questions=num_q,
                        workspace_empty=False,
                        concept_names=[topic] if evidences else None,
                    )
        else:
            if not hasattr(quiz_generator, "generate_topic_quiz"):
                raise RuntimeError("generate_topic_quiz not yet implemented on this baseline")
            scope_status = "supported" if evidences else (
                "off_domain" if scenario.get("expected_scope") == "abstain_off_domain" else "out_of_scope"
            )
            if live:
                resp = quiz_generator.generate_topic_quiz(
                    topic,
                    num_questions=num_q,
                    concept_names=[topic] if evidences else [],
                    scope_status=scope_status,
                    recent_stems=recent_stems,
                    seed=seed,
                )
            else:
                def _mock_topic(topic_prompt, instructions, **kwargs):
                    m_topic = re.search(r"<topic>(.*?)</topic>", topic_prompt)
                    t_name = m_topic.group(1) if m_topic else topic
                    kwargs.setdefault("stage", "quiz.topic_batch")
                    return _mock_study_json_for_offline(t_name, [], instructions, **kwargs)

                with patch.object(quiz_generator, "generate_topic_json", side_effect=_mock_topic):
                    resp = quiz_generator.generate_topic_quiz(
                        topic,
                        num_questions=num_q,
                        concept_names=[topic] if evidences else [],
                        scope_status=scope_status,
                        recent_stems=recent_stems,
                        seed=seed,
                    )
    finally:
        elapsed_ms = round((monotonic() - started) * 1000, 1)
        study_metrics.reset(token)

    q_dicts = [q.model_dump() for q in resp.questions]
    prompt_tok = sum(v.get("prompt_tokens", 0) for v in metrics.token_usage.values())
    comp_tok = sum(v.get("completion_tokens", 0) for v in metrics.token_usage.values())
    total_tok = sum(v.get("total_tokens", 0) for v in metrics.token_usage.values())
    gen_count = len(q_dicts)
    eval_stats = evaluate_questions(topic, q_dicts, mode=mode)

    return {
        "scenario_id": scenario["id"],
        "topic": topic,
        "mode": mode,
        "live": live,
        "expected_scope": scenario.get("expected_scope", "supported"),
        "requested_count": num_q,
        "generated_count": gen_count,
        "clean_full_set": gen_count == num_q and resp.generation_error is None,
        "generation_mode": resp.generation_mode,
        "generation_error": resp.generation_error,
        "elapsed_ms": elapsed_ms,
        "logical_llm_calls": metrics.logical_llm_calls or metrics.provider_calls,
        "provider_calls": metrics.provider_calls,
        "provider_retries": metrics.provider_retries,
        "deterministic_verified": metrics.deterministic_verified,
        "prompt_tokens": prompt_tok,
        "completion_tokens": comp_tok,
        "total_tokens": total_tok,
        "tokens_per_valid_question": round(total_tok / gen_count, 1) if gen_count else None,
        "metrics": eval_stats,
        "stems": [q["question"] for q in q_dicts],
        "sample_questions": q_dicts if live else [],
    }


def summarize_runs(runs: list[dict[str, Any]], *, mode: str) -> dict[str, Any]:
    supported_runs = [r for r in runs if r["expected_scope"] == "supported"]
    abstain_runs = [r for r in runs if r["expected_scope"] != "supported"]
    req_total = sum(r["requested_count"] for r in supported_runs)
    gen_total = sum(r["generated_count"] for r in supported_runs)
    clean_sets = sum(1 for r in supported_runs if r["clean_full_set"])
    logical_total = sum(r["logical_llm_calls"] for r in supported_runs)
    provider_total = sum(r["provider_calls"] for r in supported_runs)
    retries_total = sum(r["provider_retries"] for r in supported_runs)
    tok_total = sum(r["total_tokens"] for r in supported_runs)
    prompt_total = sum(r["prompt_tokens"] for r in supported_runs)
    comp_total = sum(r["completion_tokens"] for r in supported_runs)
    latencies = [r["elapsed_ms"] for r in supported_runs]
    error_count = sum(1 for r in supported_runs if r["generation_error"] in {"rate_limit", "timeout", "invalid_output", "quota_exceeded"})
    abstain_ok = sum(1 for r in abstain_runs if r["generated_count"] == 0 and r["logical_llm_calls"] == 0)

    pos_dist = Counter()
    q_types = Counter()
    q_sources = Counter()
    for r in supported_runs:
        pos_dist.update(r["metrics"]["correct_index_distribution"])
        q_types.update(r["metrics"]["question_types"])
        q_sources.update(r["metrics"]["question_sources"])

    return {
        "mode": mode,
        "supported_scenarios": len(supported_runs),
        "abstain_scenarios": len(abstain_runs),
        "abstain_zero_llm_pass": f"{abstain_ok}/{len(abstain_runs)}",
        "requested_questions": req_total,
        "generated_questions": gen_total,
        "yield_rate": round(gen_total / req_total, 4) if req_total else 0.0,
        "clean_full_set_rate": round(clean_sets / len(supported_runs), 4) if supported_runs else 0.0,
        "avg_logical_llm_calls": round(logical_total / len(supported_runs), 2) if supported_runs else 0.0,
        "avg_provider_calls": round(provider_total / len(supported_runs), 2) if supported_runs else 0.0,
        "total_provider_retries": retries_total,
        "total_prompt_tokens": prompt_total,
        "total_completion_tokens": comp_total,
        "total_tokens": tok_total,
        "tokens_per_valid_question": round(tok_total / gen_total, 1) if gen_total else None,
        "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else 0.0,
        "failure_rate": round(error_count / len(supported_runs), 4) if supported_runs else 0.0,
        "correct_index_distribution": dict(sorted(pos_dist.items())),
        "question_types": dict(q_types),
        "question_sources": dict(q_sources),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="State 8.4 Quiz Evaluation Runner")
    parser.add_argument("--modes", nargs="+", default=["document_grounded", "topic_based"], choices=["document_grounded", "topic_based"])
    parser.add_argument("--splits", nargs="+", default=["development", "held_out"], choices=["development", "held_out", "live_representative"])
    parser.add_argument("--live", action="store_true", help="Call live Groq API on small representative set")
    parser.add_argument("--output", required=True, help="Output JSON file path")
    args = parser.parse_args()

    data = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))
    scenarios: list[dict[str, Any]] = []
    if "live_representative" in args.splits:
        all_by_id = {s["id"]: s for s in data["development"] + data["held_out"]}
        scenarios = [all_by_id[sid] for sid in data["live_representative_ids"]]
    else:
        for sp in args.splits:
            scenarios.extend(data[sp])

    results_by_mode: dict[str, list[dict[str, Any]]] = {}
    repeat_dedup: dict[str, dict[str, float]] = {}

    for mode in args.modes:
        mode_runs: list[dict[str, Any]] = []
        mode_dedup: dict[str, float] = {}
        for idx, sc in enumerate(scenarios):
            run1 = run_single_scenario(sc, mode=mode, live=args.live, seed=100 + idx)
            mode_runs.append(run1)
            if sc.get("repeat_for_dedup") and sc.get("expected_scope") == "supported" and (not args.live or sc["id"] == "DEV-01"):
                run2 = run_single_scenario(
                    sc,
                    mode=mode,
                    live=args.live,
                    recent_stems=run1["stems"],
                    seed=200 + idx,
                )
                mode_dedup[sc["id"]] = compute_cross_attempt_duplication(run1["stems"], run2["stems"])
        results_by_mode[mode] = mode_runs
        repeat_dedup[mode] = mode_dedup

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model": settings.GROQ_MODEL,
        "live": args.live,
        "human_verified": False,
        "splits": args.splits,
        "summaries": {m: summarize_runs(runs, mode=m) for m, runs in results_by_mode.items()},
        "cross_attempt_duplication": repeat_dedup,
        "runs": results_by_mode,
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved evaluation results to {out_path}")
    for m, summary in payload["summaries"].items():
        print(f"  [{m}] yield={summary['yield_rate']} clean={summary['clean_full_set_rate']} "
              f"logical_calls={summary['avg_logical_llm_calls']} tok/q={summary['tokens_per_valid_question']} "
              f"pos_dist={summary['correct_index_distribution']} cross_dup={repeat_dedup[m]}")


if __name__ == "__main__":
    main()
