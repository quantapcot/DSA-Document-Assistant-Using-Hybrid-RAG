"""Build versioned State 4 datasets without modifying immutable historical datasets.

Outputs under evaluation/state4/datasets/:
1. benchmark_40_v2.jsonl  - Audited 40-question benchmark with source-error flags and refined KUs.
2. robustness_v2.jsonl    - Fixed paraphrase Case-ID collision (ROB_PARA_01..03 vs S3_PARA_01..03) + multi-turn + neg controls.
3. heldout_20_v1.jsonl    - 20 brand-new independent held-out questions grounded in exact corpus chunk_ids.
4. dataset_manifest_v4.json - SHA-256 checksums and provenance metadata (human_validated=false until Owner approves).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(r"D:\DSA-State2-Review")
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / ".local-qa" / "live"))

from evaluation.state4.run_manifest import compute_file_sha256

ORIG_Q40_PATH = REPO / "evaluation" / "datasets" / "questions_40.jsonl"
CHUNKS_PATH = REPO / "evaluation" / "artifacts" / "recursive_512_100" / "chunks.jsonl"
OUT_DIR = REPO / "evaluation" / "state4" / "datasets"

Q40_AUDITS: dict[str, dict[str, Any]] = {
    "Q001": {
        "source_document_error_flag": False,
        "audit_note": "Gấp đôi dung lượng là một chiến lược phổ biến (như ví dụ giáo trình), không phải bắt buộc cho mọi triển khai Dynamic Array (ví dụ hệ số 1.5x). Mảng C++ vector có kiểu phần tử cố định.",
    },
    "Q005": {
        "source_document_error_flag": False,
        "audit_note": "Cần phân biệt rõ ngưỡng thu nhỏ r_d (vd 1/4) và tỷ lệ lấp đầy mục tiêu sau thu nhỏ r_i (vd 1/2, với r_d < r_i); không đánh đồng r_i với hệ số mở rộng.",
    },
    "Q016": {
        "source_document_error_flag": False,
        "audit_note": "Điều kiện cân bằng chiều cao |skew| <= 1 phải thỏa tại MỌI nút trong cây AVL, không chỉ ở hai cây con bất kỳ.",
    },
    "Q026": {
        "source_document_error_flag": False,
        "audit_note": "Khi so sánh Quick Sort cần nêu rõ không gian ngăn xếp đệ quy trung bình O(log n) nhưng trường hợp xấu nhất O(n) với đệ quy tiêu chuẩn, trừ khi tối ưu đệ quy đuôi.",
    },
    "Q029": {
        "source_document_error_flag": True,
        "audit_note": "LỖI TÀI LIỆU NGUỒN & KU1 GỐC: Tài liệu nguồn và KU1 gốc đánh đồng Big O = worst-case, Big Omega = best-case, Big Theta = average-case. Về mặt toán học hình thức, O/Omega/Theta là cận trên/cận dưới/cận chặt tiệm cận áp dụng cho mọi trường hợp (tốt nhất, trung bình hoặc xấu nhất).",
        "reference_answer_v2": (
            "Về mặt toán học hình thức, Big O (O) biểu diễn cận trên tiệm cận, Big Omega (Ω) biểu diễn cận dưới tiệm cận, "
            "và Big Theta (Θ) biểu diễn cận chặt tiệm cận (vừa là cận trên vừa là cận dưới) — cả ba ký hiệu đều có thể áp dụng cho "
            "trường hợp xấu nhất, tốt nhất hoặc trung bình. (Lưu ý: một số tài liệu nguồn sơ cấp trong corpus minh họa giản lược "
            "O/Ω/Θ gắn với xấu nhất/tốt nhất/trung bình; cần phân biệt lỗi sư phạm của tài liệu nguồn với lỗi hệ thống.) "
            "Khi rút gọn biểu thức độ phức tạp, bỏ các hằng số nhân và giữ lại số hạng bậc tăng trưởng cao nhất "
            "(ví dụ O(n^2 + 2n + 3) rút gọn thành O(n^2))."
        ),
        "required_knowledge_units_v2": [
            {
                "ku_id": "KU1",
                "description": "Phân biệt đúng Big O (cận trên tiệm cận), Big Ω (cận dưới tiệm cận), Big Θ (cận chặt tiệm cận) và không đồng nhất tuyệt đối với worst/best/average case.",
                "evidence_mode": "single",
            },
            {
                "ku_id": "KU2",
                "description": "Bỏ hằng số và chọn số hạng bậc tăng trưởng cao nhất làm đại diện (vd O(n^2 + 2n + 3) -> O(n^2)).",
                "evidence_mode": "single",
            },
        ],
    },
    "Q030": {
        "source_document_error_flag": False,
        "audit_note": "Cần phân biệt Space Complexity (tổng không gian) với Auxiliary Space (không gian phụ trợ), và lưu ý vòng đời tự động trên Stack (RAII trong C++) so với cấp phát động trên Heap.",
    },
    "Q036": {
        "source_document_error_flag": False,
        "audit_note": "Universal Hashing đảm bảo độ dài chuỗi KỲ VỌNG E[X_i] <= 1 + (n-1)/m = O(1), KHÔNG đảm bảo độ dài chuỗi cực đại O(1) với xác suất cao.",
    },
}

HELDOUT_20_SPECS: list[dict[str, Any]] = [
    {
        "query_id": "HO4-01",
        "topic": "Disjoint Set / Union-Find",
        "language": "vi",
        "difficulty": "basic",
        "question_type": "conceptual",
        "evidence_requirement": "single",
        "query": "Hệ thống các tập không giao nhau (Disjoint-Set-Union — DSU) quản lý các phần tử ban đầu như thế nào và hai phép toán cơ sở union_sets(x, y), find_set(x) thực hiện chức năng gì?",
        "reference_answer": "Ban đầu trong DSU, mỗi phần tử thuộc về một tập riêng biệt. Hai phép xử lý cơ sở gồm: union_sets(x, y) hợp nhất tập chứa phần tử x với tập chứa phần tử y thành một tập; và find_set(x) xác định tập chứa phần tử x bằng cách trả về một phần tử đại diện (representative) của tập đó.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Khởi tạo mỗi phần tử thuộc một tập riêng biệt."},
            {"ku_id": "KU2", "description": "union_sets(x, y) hợp nhất hai tập chứa x và y; find_set(x) trả về phần tử đại diện của tập chứa x."},
        ],
        "supporting_chunk_ids": ["969fba72a66a54b73d06ebd8"],
    },
    {
        "query_id": "HO4-02",
        "topic": "Graph Algorithms (SCC)",
        "language": "vi",
        "difficulty": "basic",
        "question_type": "conceptual",
        "evidence_requirement": "single",
        "query": "Trong đồ thị có hướng, Thành phần liên thông mạnh (Strongly Connected Component — SCC) được định nghĩa như thế nào?",
        "reference_answer": "Trong một đồ thị có hướng, Thành phần liên thông mạnh (SCC) là một tập các đỉnh sao cho với mọi cặp đỉnh u và v thuộc tập đó, đều tồn tại đường đi có hướng từ u tới v và đồng thời tồn tại đường đi có hướng từ v tới u.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Định nghĩa trên đồ thị có hướng: mọi cặp đỉnh u, v trong cùng SCC đều có đường đi từ u tới v và từ v tới u."},
        ],
        "supporting_chunk_ids": ["ad9ff38869efb7ecfbd8d4fa"],
    },
    {
        "query_id": "HO4-03",
        "topic": "Graph Algorithms (Topological Sort)",
        "language": "en",
        "difficulty": "medium",
        "question_type": "analytical",
        "evidence_requirement": "single",
        "query": "What is the formal definition of a Topological Order of a directed graph G = (V, E), and what structural condition on G is necessary and sufficient for a topological ordering to exist?",
        "reference_answer": "A Topological Order of a directed graph G = (V, E) is an ordering f on the vertices such that every directed edge (u, v) in E satisfies f(u) < f(v). A directed graph admits a topological ordering if and only if it is a Directed Acyclic Graph (DAG), meaning it contains no directed cycle.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Ordering f on V such that every edge (u, v) in E satisfies f(u) < f(v)."},
            {"ku_id": "KU2", "description": "Exists if and only if G is a Directed Acyclic Graph (DAG, no directed cycle)."},
        ],
        "supporting_chunk_ids": ["da3f62a92a8bf6da119f1809"],
    },
    {
        "query_id": "HO4-04",
        "topic": "Trees (Trie)",
        "language": "vi",
        "difficulty": "medium",
        "question_type": "conceptual",
        "evidence_requirement": "multi",
        "query": "Cây tiền tố (Trie) biểu diễn khóa lưu trữ như thế nào và làm sao phân biệt một đường đi ứng với khóa thực sự có trong tập với một tiền tố trung gian?",
        "reference_answer": "Trong cây tiền tố (Trie), khóa không được lưu tường minh tại nút mà được xác định bởi đường đi khi duyệt từ gốc tới nút đó (mỗi nút/cạnh mang nhãn một ký tự/thành phần). Vì một tiền tố trung gian trên đường đi có thể không phải là khóa thuộc tập cần xét, người ta dùng mảng/cờ đánh dấu các nút kết thúc khóa hợp lệ hoặc bổ sung một ký tự đặc biệt đánh dấu kết thúc khóa.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Khóa không lưu tường minh tại nút mà xác định theo đường đi từ gốc tới nút."},
            {"ku_id": "KU2", "description": "Phân biệt khóa hợp lệ với tiền tố trung gian bằng mảng/cờ đánh dấu nút kết thúc hoặc ký tự kết thúc đặc biệt."},
        ],
        "supporting_chunk_ids": ["e521dab394f788fbcb88fa0b", "ca190792bd6f9e0fae49cd63"],
    },
    {
        "query_id": "HO4-05",
        "topic": "Dynamic Programming (Memoization)",
        "language": "en",
        "difficulty": "medium",
        "question_type": "comparative",
        "evidence_requirement": "single",
        "query": "When modeling Dynamic Programming subproblem dependencies as a DAG, how do the Top-Down and Bottom-Up evaluation strategies differ?",
        "reference_answer": "Top-Down evaluates subproblems recursively while recording computed subproblem solutions in a memo table and reusing them (recursion + memoization). Bottom-Up evaluates subproblems iteratively (usually via loops) in topological sort order of the subproblem dependency DAG so each subproblem's dependencies are already computed.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Top-Down uses recursion combined with a memo table to store and reuse subproblem solutions."},
            {"ku_id": "KU2", "description": "Bottom-Up solves subproblems iteratively in topological sort order of the subproblem DAG."},
        ],
        "supporting_chunk_ids": ["cdf6e9460379d4445c2f19eb"],
    },
    {
        "query_id": "HO4-06",
        "topic": "Trees & Heaps (Linear Build Heap)",
        "language": "en",
        "difficulty": "hard",
        "question_type": "analytical",
        "evidence_requirement": "multi",
        "query": "Why does building a binary max-heap by calling max_heapify_down from leaves up take O(n) time whereas inserting n items one by one via max_heapify_up takes Omega(n log n) time in the worst case?",
        "reference_answer": "Inserting n items sequentially calls max_heapify_up from root downward, so worst-case swaps sum node depths sum_{i=0}^{n-1} log(i) = log(n!) = Omega(n log n). Treating the full array as a complete binary tree and calling max_heapify_down from leaves upward sums node heights sum_{i=0}^{n-1} (log n - log i) = log(n^n / n!) = O(n), because most nodes are near the leaves with small height.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Repeated insertion with max_heapify_up sums depths ~ log(n!) = Omega(n log n)."},
            {"ku_id": "KU2", "description": "Bottom-up max_heapify_down sums heights (log n - log i) = O(n) since most nodes have small height."},
        ],
        "supporting_chunk_ids": ["00430b24ca1465159b651f1f", "fe1340bb0ce27b57511c74fc"],
    },
    {
        "query_id": "HO4-07",
        "topic": "Sorting (Counting Sort)",
        "language": "en",
        "difficulty": "medium",
        "question_type": "analytical",
        "evidence_requirement": "single",
        "query": "How does Counting Sort extend Direct Access Array Sort to support duplicate keys while preserving sorting stability?",
        "reference_answer": "Instead of storing only a single item at each array index, Counting Sort stores a chain (a sequence data structure preserving insertion order) at each key index. Each item x is inserted at the end (insert_last) of the chain at index x.key, and the sorted output is obtained by reading through all chains in sequential index order, preserving relative order of equal keys.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Store an order-preserving chain/sequence at each key index instead of a single slot."},
            {"ku_id": "KU2", "description": "Append each item to the end of chain[x.key] and concatenate chains in index order to preserve stability."},
        ],
        "supporting_chunk_ids": ["a262184f0ba323a14f92695e"],
    },
    {
        "query_id": "HO4-08",
        "topic": "Graph Algorithms (Johnson's Reweighting)",
        "language": "en",
        "difficulty": "hard",
        "question_type": "analytical",
        "evidence_requirement": "multi",
        "query": "In Johnson's algorithm, why does reweighting edges as w'(u, v) = w(u, v) + h(u) - h(v) with a vertex potential function h: V -> Z preserve shortest paths, whereas adding a constant positive offset to every edge fails?",
        "reference_answer": "Adding a constant positive offset to every edge biases against paths with more edges and therefore does not preserve shortest paths. Under potential reweighting w'(u, v) = w(u, v) + h(u) - h(v), the intermediate potentials along any path pi = (v_0, ..., v_k) telescope, giving w'(pi) = w(pi) + h(v_0) - h(v_k). Because h(v_0) - h(v_k) depends only on the endpoints and not on the path chosen, shortest paths between v_0 and v_k are preserved.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Adding a constant offset biases toward paths with fewer edges and breaks shortest paths."},
            {"ku_id": "KU2", "description": "Potential terms telescope so w'(pi) = w(pi) + h(v_0) - h(v_k), depending only on endpoints and preserving shortest paths."},
        ],
        "supporting_chunk_ids": ["7878ea0c401d6450c84ad52c", "ddf8692c8addcbc016dc26f0", "7a6407e3b9c0979be37ccf06"],
    },
    {
        "query_id": "HO4-09",
        "topic": "Graph Algorithms (Johnson's APSP)",
        "language": "en",
        "difficulty": "hard",
        "question_type": "application",
        "evidence_requirement": "multi",
        "query": "What are the main steps of Johnson's algorithm to compute All-Pairs Shortest Paths (APSP), including how it detects negative-weight cycles and recovers original distances?",
        "reference_answer": "Johnson's algorithm adds an auxiliary super-source vertex x connected to every v in V with 0-weight edges to form G_x, then runs Bellman-Ford from x to compute delta_x(x, v). If any delta_x(x, v) = -infinity, it aborts due to a negative-weight cycle. Otherwise, it reweights edges w'(u, v) = w(u, v) + delta_x(x, u) - delta_x(x, v) >= 0, runs Dijkstra from every vertex u on G', and recovers original distances via delta(u, v) = delta'(u, v) - delta_x(x, u) + delta_x(x, v).",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Add vertex x with 0-weight edges to all v and run Bellman-Ford; abort if any distance is -infinity (negative cycle)."},
            {"ku_id": "KU2", "description": "Reweight edges using potentials delta_x(x, .), run Dijkstra from each u, and un-shift distances delta(u,v) = delta'(u,v) - h(u) + h(v)."},
        ],
        "supporting_chunk_ids": ["3af62f34486bc78f4665f6ee", "5e0107766e68f4b3dea4486d"],
    },
    {
        "query_id": "HO4-10",
        "topic": "Graph Algorithms (APSP Comparison)",
        "language": "en",
        "difficulty": "medium",
        "question_type": "comparative",
        "evidence_requirement": "single",
        "query": "Compare the time complexities of running Bellman-Ford |V| times, Johnson's algorithm, and Floyd-Warshall for All-Pairs Shortest Paths (APSP), especially on dense graphs.",
        "reference_answer": "Running Bellman-Ford |V| times (or DP bounded by k edges) takes O(|V|^2 * |E|), which is O(|V|^4) on dense graphs. Johnson's algorithm achieves O(|V|^2 log |V| + |V| * |E|), which becomes O(|V|^3) on dense graphs. Floyd-Warshall achieves Theta(|V|^3) with a simpler dynamic program, matching Johnson's asymptotic complexity on dense graphs.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "|V| runs of Bellman-Ford take O(|V|^2 |E|) = O(|V|^4) on dense graphs."},
            {"ku_id": "KU2", "description": "Johnson takes O(|V|^2 log |V| + |V||E|) = O(|V|^3) dense; Floyd-Warshall achieves Theta(|V|^3) directly via DP."},
        ],
        "supporting_chunk_ids": ["eea9619dbc254af657276e4e"],
    },
    {
        "query_id": "HO4-11",
        "topic": "Trees (Fenwick Tree / BIT)",
        "language": "vi",
        "difficulty": "medium",
        "question_type": "conceptual",
        "evidence_requirement": "multi",
        "query": "Cây chỉ số nhị phân (Fenwick Tree / BIT) thường được dùng cho bài toán nào và phần tử tree[idx] lưu trữ tổng của đoạn chỉ số nào theo bit 1 cuối cùng r?",
        "reference_answer": "Cây chỉ số nhị phân (Fenwick Tree / BIT) ban đầu được đề xuất cho nén dữ liệu và ngày nay thường dùng để lưu trữ tần số xuất hiện và tính tổng tiền tố (tần số tích lũy) với độ phức tạp xấu nhất O(m log n) nhưng tốn ít bộ nhớ và dễ cài đặt. Với r là vị trí bit 1 cuối cùng trong biểu diễn nhị phân của idx, tree[idx] lưu tổng các tần số từ chỉ số (idx - 2^r + 1) đến idx.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Dùng để lưu trữ tần số xuất hiện và truy vấn tổng tiền tố với chi phí O(log n) mỗi thao tác, ít bộ nhớ và dễ lập trình."},
            {"ku_id": "KU2", "description": "tree[idx] lưu tổng từ chỉ số (idx - 2^r + 1) đến idx, với r là vị trí bit 1 cuối cùng của idx."},
        ],
        "supporting_chunk_ids": ["98e7022ae8e05301e5abb439", "f469fb3882ec48f77c592167", "a11c2420d9382b2f4f2fb8d7"],
    },
    {
        "query_id": "HO4-12",
        "topic": "String Matching (KMP)",
        "language": "vi",
        "difficulty": "medium",
        "question_type": "conceptual",
        "evidence_requirement": "multi",
        "query": "Trong giải thuật Knuth-Morris-Pratt (KMP), hàm tiền tố (Prefix function) p(j) của xâu mẫu P được định nghĩa như thế nào và mục đích tiền xử lý xâu mẫu P là gì?",
        "reference_answer": "Trong giải thuật KMP, cần tiền xử lý xâu mẫu P để xác định sự xuất hiện lặp lại của các tiền tố (prefix) bên trong chính mẫu P, từ đó tránh so khớp lại từ đầu khi gặp vị trí không khớp. Hàm tiền tố p(j) được định nghĩa là độ dài của tiền tố (prefix) dài nhất của xâu con P[0..j] mà đồng thời là hậu tố (suffix) của P[1..j].",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Tiền xử lý xâu mẫu P để xác định sự xuất hiện các prefix trong mẫu nhằm dịch mẫu hiệu quả khi lệch khớp."},
            {"ku_id": "KU2", "description": "p(j) là độ dài prefix dài nhất của P[0..j] đồng thời là suffix của P[1..j]."},
        ],
        "supporting_chunk_ids": ["7638806b673708d07e3e613a", "d5c1f773ef2afd32b349b3a9"],
    },
    {
        "query_id": "HO4-13",
        "topic": "Graph Algorithms (MST Properties)",
        "language": "vi",
        "difficulty": "medium",
        "question_type": "analytical",
        "evidence_requirement": "multi",
        "query": "Khi nào Cây khung nhỏ nhất (MST) của đồ thị là duy nhất, chu trình âm có ảnh hưởng tới thuật toán tìm MST không, và làm thế nào tìm cây khung cực đại hoặc cực tiểu theo tích các trọng số dương?",
        "reference_answer": "Nếu trọng số của tất cả các cạnh đều đôi một khác nhau thì cây khung tối thiểu là duy nhất. Sự tồn tại chu trình âm không ảnh hưởng tới giải thuật tìm MST. Để tìm cây khung cực đại, chỉ cần đổi dấu trọng số w thành -w; để tìm cây khung cực tiểu theo tích các trọng số dương, thay mỗi trọng số w > 0 bằng log(w) rồi tìm MST theo tổng trọng số.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "MST duy nhất khi trọng số các cạnh đôi một khác nhau; chu trình âm không ảnh hưởng đến tìm MST."},
            {"ku_id": "KU2", "description": "Tìm cây khung cực đại bằng đổi w -> -w; tìm cây khung cực tiểu theo tích trọng số dương bằng đổi w -> log(w)."},
        ],
        "supporting_chunk_ids": ["a41ab43255d428f22ede78f1", "8c6a2a0dced19344fa567008"],
    },
    {
        "query_id": "HO4-14",
        "topic": "Complexity & DP (Pseudopolynomial)",
        "language": "en",
        "difficulty": "hard",
        "question_type": "analytical",
        "evidence_requirement": "multi",
        "query": "What is a pseudopolynomial-time algorithm, and why is an O(nT) dynamic programming algorithm for Subset Sum exponential rather than polynomial when integer bit-width w = n?",
        "reference_answer": "An algorithm runs in pseudopolynomial time if its running time is bounded by a polynomial in both the input size (number of items) and the numerical values of the input integers (e.g., O(nT)). It is truly polynomial only when the integers are polynomially bounded in n (T = n^{O(1)}). On a w-bit word RAM where T <= 2^w, if w = n then T can be up to 2^n, making O(nT) = O(n * 2^n), which is exponential in the input size.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Pseudopolynomial time is polynomial in input size and numerical value of input integers, polynomial only if integers are n^{O(1)}."},
            {"ku_id": "KU2", "description": "With w-bit integers and w = n, T can reach 2^n, so O(nT) = O(n 2^n) is exponential."},
        ],
        "supporting_chunk_ids": ["613010d9d1ead6b02d8675e0", "8cc846ab771a60bdf1dfeb7e"],
    },
    {
        "query_id": "HO4-15",
        "topic": "Hashing (Collision Resolution)",
        "language": "vi",
        "difficulty": "basic",
        "question_type": "comparative",
        "evidence_requirement": "single",
        "query": "Trong bảng băm (Hash Table), hai phương pháp xử lý đụng độ Chaining và Open Addressing khác nhau cơ bản ở điểm nào?",
        "reference_answer": "Khi hai khóa cho ra cùng một chỉ số băm (collision): Chaining lưu trữ các phần tử đụng độ trong một danh sách liên kết (Linked List / chuỗi) gắn tại chính chỉ số mảng đó; còn Open Addressing tìm kiếm một ô trống khả dụng khác trực tiếp bên trong bảng băm để đặt phần tử.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Chaining dùng danh sách liên kết/chuỗi tại vị trí chỉ số bị đụng độ."},
            {"ku_id": "KU2", "description": "Open Addressing dò tìm ô trống khả dụng tiếp theo ngay trong mảng bảng băm."},
        ],
        "supporting_chunk_ids": ["999212f605c9373d8420dcf5", "5a8a6d2f95bb39548475a517"],
    },
    {
        "query_id": "HO4-16",
        "topic": "Graph Algorithms (Dijkstra Data Structure)",
        "language": "vi",
        "difficulty": "medium",
        "question_type": "application",
        "evidence_requirement": "multi",
        "query": "Thuật toán Dijkstra sử dụng cấu trúc Changeable Priority Queue hỗ trợ những thao tác nào và cách liên kết với Dictionary giúp thực hiện decrease_key như thế nào?",
        "reference_answer": "Dijkstra duyệt và thư giãn cạnh theo thứ tự khoảng cách tăng dần nhờ Changeable Priority Queue hỗ trợ build(X), delete_min() và decrease_key(id, k). Cấu trúc này được cài đặt bằng cách liên kết chéo (cross-link) một Priority Queue Q' với một Dictionary D ánh xạ từ ID đỉnh (0..|V|-1, có thể dùng mảng truy cập trực tiếp) tới vị trí phần tử tương ứng trong Q' để tìm và giảm khóa nhanh.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Changeable Priority Queue hỗ trợ build(X), delete_min(), và decrease_key(id, k)."},
            {"ku_id": "KU2", "description": "Liên kết chéo Priority Queue Q' với Dictionary D (hoặc mảng trực tiếp theo ID đỉnh) để tra cứu vị trí cần decrease_key."},
        ],
        "supporting_chunk_ids": ["04441458e2b99b01a257a95f", "8e0c0c2392d09b3d0bb53f8d"],
    },
    {
        "query_id": "HO4-17",
        "topic": "Graph Algorithms (Bellman-Ford Simple Paths)",
        "language": "vi",
        "difficulty": "medium",
        "question_type": "analytical",
        "evidence_requirement": "single",
        "query": "Trong phân tích thuật toán Bellman-Ford, điều kiện nào đảm bảo rằng nếu khoảng cách ngắn nhất delta(s, v) là hữu hạn thì luôn tồn tại một đường đi ngắn nhất đơn (simple shortest path) tới v?",
        "reference_answer": "Nếu đồ thị không chứa chu trình có trọng số âm (negative-weight cycle) và delta(s, v) là hữu hạn, thì luôn tồn tại một đường đi ngắn nhất đơn (không lặp đỉnh) từ s tới v; bởi mọi chu trình trên đường đi đều có tổng trọng số không âm nên có thể loại bỏ mà không làm tăng tổng trọng số.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Đồ thị không chứa chu trình trọng số âm và khoảng cách delta(s, v) hữu hạn đảm bảo tồn tại đường đi ngắn nhất đơn."},
        ],
        "supporting_chunk_ids": ["3c9393eec73f3a28ad4d3ae4"],
    },
    {
        "query_id": "HO4-18",
        "topic": "Sorting (Heap Sort Complexity)",
        "language": "vi",
        "difficulty": "medium",
        "question_type": "analytical",
        "evidence_requirement": "multi",
        "query": "Tại sao dù bước dựng Heap ban đầu (Linear Build Heap) chỉ tốn O(n) thời gian, tổng độ phức tạp thời gian của Heap Sort vẫn là O(n log n)?",
        "reference_answer": "Mặc dù build_heap theo hướng từ lá lên gốc bằng max_heapify_down chỉ tốn O(n), Heap Sort vẫn phải thực hiện n thao tác lấy phần tử lớn nhất (delete_max) và khôi phục tính chất heap, mỗi thao tác tốn O(log n). Do đó bước dựng heap O(n) không làm giảm bậc tăng trưởng tiệm cận O(n log n) của toàn bộ thuật toán Heap Sort.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Linear Build Heap tốn O(n) nhưng n lần delete_max mỗi lần tốn O(log n)."},
            {"ku_id": "KU2", "description": "Tổng thời gian vẫn bị chi phối bởi O(n log n) của giai đoạn trích xuất/sắp xếp."},
        ],
        "supporting_chunk_ids": ["6e3816c022bcfefb74cf0fa7", "fe1340bb0ce27b57511c74fc"],
    },
    {
        "query_id": "HO4-19",
        "topic": "Trees & Heaps (Augmented AVL Priority Queue)",
        "language": "vi",
        "difficulty": "hard",
        "question_type": "application",
        "evidence_requirement": "single",
        "query": "Làm thế nào để tăng cường (augment) một Sequence AVL Tree nhằm cài đặt Priority Queue có find_max() chạy trong O(1) mà vẫn giữ delete_max() trong O(log n)?",
        "reference_answer": "Lưu các phần tử trong Sequence AVL Tree và duy trì thuộc tính tăng cường trên cây con node.max là con trỏ tới nút có khóa lớn nhất trong cây con gốc node. Vì đây là thuộc tính cây con (subtree property), chi phí cập nhật chỉ tăng thêm hệ số hằng, giúp find_max() chạy trong O(1) tại gốc trong khi delete_max() và các thao tác cập nhật vẫn giữ O(log n).",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Duy trì thuộc tính cây con node.max trỏ tới phần tử lớn nhất trong cây con gốc node (chi phí hằng số)."},
            {"ku_id": "KU2", "description": "Đạt find_max() trong O(1) và delete_max() trong O(log n)."},
        ],
        "supporting_chunk_ids": ["bba423b5d678a4ff3cc7c434"],
    },
    {
        "query_id": "HO4-20",
        "topic": "Trees (Height Balance Schemes)",
        "language": "vi",
        "difficulty": "basic",
        "question_type": "conceptual",
        "evidence_requirement": "single",
        "query": "Một cây nhị phân tìm kiếm được gọi là cân bằng (balanced) khi thỏa điều kiện gì dưới các thao tác động, và tài liệu liệt kê những lược đồ cân bằng tiêu biểu nào ngoài AVL?",
        "reference_answer": "Một cây nhị phân được gọi là cân bằng (balanced) nếu nó duy trì chiều cao h = O(log n) (với n là số nút) dưới các thao tác động (thêm/xóa). Ngoài AVL Tree (lược đồ đầu tiên), tài liệu liệt kê các lược đồ cân bằng tiêu biểu khác như Red-Black Trees, Splay Trees và 2-3 Trees.",
        "required_knowledge_units": [
            {"ku_id": "KU1", "description": "Duy trì chiều cao h = O(log n) dưới các thao tác động."},
            {"ku_id": "KU2", "description": "Liệt kê các lược đồ cân bằng trong tài liệu: AVL, Red-Black Trees, Splay Trees, 2-3 Trees."},
        ],
        "supporting_chunk_ids": ["b7fbc7722c065301d23c6332"],
    },
]


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    chunks = [json.loads(l) for l in CHUNKS_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    chunk_by_id = {c["chunk_id"]: c for c in chunks}

    # 1. Build benchmark_40_v2.jsonl (preserving original immutable file)
    orig_q40 = [json.loads(l) for l in ORIG_Q40_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(orig_q40) == 40
    q40_v2: list[dict[str, Any]] = []
    for row in orig_q40:
        qid = row["query_id"]
        audit = Q40_AUDITS.get(qid, {})
        item = dict(row)
        item["dataset_version"] = "s4_benchmark_40_v2"
        item["human_validation_status"] = "PENDING_HUMAN_VALIDATION"
        item["source_document_error_flag"] = bool(audit.get("source_document_error_flag", False))
        item["audit_note"] = audit.get("audit_note", "Không phát hiện sai lệch học thuật trọng yếu; chờ xác thực đối chiếu tài liệu gốc.")
        item["reference_answer_original"] = row["reference_answer"]
        if "reference_answer_v2" in audit:
            item["reference_answer_v2"] = audit["reference_answer_v2"]
        else:
            item["reference_answer_v2"] = row["reference_answer"]
        if "required_knowledge_units_v2" in audit:
            item["required_knowledge_units_v2"] = audit["required_knowledge_units_v2"]
        else:
            item["required_knowledge_units_v2"] = row["required_knowledge_units"]
        q40_v2.append(item)

    p_q40 = OUT_DIR / "benchmark_40_v2.jsonl"
    p_q40.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in q40_v2) + "\n", encoding="utf-8")

    # 2. Build heldout_20_v1.jsonl verifying every supporting_chunk_id actually exists in chunks.jsonl!
    assert len(HELDOUT_20_SPECS) == 20
    heldout_v1: list[dict[str, Any]] = []
    for spec in HELDOUT_20_SPECS:
        refs = []
        for cid in spec["supporting_chunk_ids"]:
            assert cid in chunk_by_id, f"Missing chunk_id {cid} for {spec['query_id']}"
            c = chunk_by_id[cid]
            refs.append({
                "chunk_id": cid,
                "filename": c["filename"],
                "page": int(c["page"]),
                "excerpt": " ".join(c["text"].split())[:420],
            })
        item = dict(spec)
        item["dataset_version"] = "s4_heldout_20_v1"
        item["human_validation_status"] = "PENDING_HUMAN_VALIDATION"
        item["derived_from_candidate_output"] = False
        item["supporting_evidence_refs"] = refs
        heldout_v1.append(item)

    p_ho20 = OUT_DIR / "heldout_20_v1.jsonl"
    p_ho20.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in heldout_v1) + "\n", encoding="utf-8")

    # 3. Build robustness_v2.jsonl (fixes ROB_PARA_01..03 vs S3_PARA_01..03 Case-ID collision!)
    from state2_live_runner import load_protocol_inputs
    orig_rob = load_protocol_inputs()["robustness_cases"]
    rob_v2: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for r in orig_rob:
        cid = r["case_id"]
        assert cid not in seen_ids
        seen_ids.add(cid)
        entry = dict(r)
        entry["dataset_version"] = "s4_robustness_v2"
        entry["origin"] = "state2_original_robustness"
        entry["human_validation_status"] = "PENDING_HUMAN_VALIDATION"
        rob_v2.append(entry)

    # Distinct, non-colliding State 3 Vietnamese paraphrases (root-cause fix for Task 2.2!)
    s3_extra_cases = [
        {
            "case_id": "S3_PARA_01",
            "category": "paraphrase_vi_state3",
            "language": "vi",
            "linked_query_id": "Q016",
            "origin": "state3_disambiguated_from_ROB_PARA_01",
            "query": "Làm thế nào để giữ cho cây nhị phân tìm kiếm luôn cân bằng chiều cao bằng phép quay?",
            "expected_behavior": "grounded_answer",
            "expected_answer": "Cây AVL duy trì độ lệch chiều cao (skew) tại mỗi nút trong {-1, 0, 1} bằng phép quay đơn (quay trái/phải) khi lệch cùng phía và phép quay kép (phải-trái hoặc trái-phải) khi lệch khác phía.",
            "dataset_version": "s4_robustness_v2",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
        },
        {
            "case_id": "S3_PARA_02",
            "category": "paraphrase_vi_state3",
            "language": "vi",
            "linked_query_id": "Q026",
            "origin": "state3_disambiguated_from_ROB_PARA_02",
            "query": "Thuật toán chia mảng quanh phần tử chốt pivot có độ phức tạp trung bình bao nhiêu?",
            "expected_behavior": "grounded_answer",
            "expected_answer": "Thuật toán Quick Sort (chia mảng quanh chốt pivot) có độ phức tạp thời gian trung bình là O(n log n) (trong khi riêng thao tác phân hoạch partition mỗi bước tốn O(n) và trường hợp xấu nhất là O(n^2)).",
            "dataset_version": "s4_robustness_v2",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
        },
        {
            "case_id": "S3_PARA_03",
            "category": "paraphrase_vi_state3",
            "language": "vi",
            "linked_query_id": "Q019",
            "origin": "state3_disambiguated_from_ROB_PARA_03",
            "query": "Cách duyệt đồ thị từng lớp theo hàng đợi FIFO hoạt động như thế nào?",
            "expected_behavior": "grounded_answer",
            "expected_answer": "BFS (Breadth-First Search) duyệt đồ thị theo từng mức/lớp khoảng cách tăng dần từ đỉnh nguồn bằng hàng đợi FIFO: đánh dấu đỉnh nguồn, đưa vào hàng đợi, lần lượt lấy đỉnh ở đầu hàng đợi và đưa các đỉnh kề chưa thăm vào cuối hàng đợi.",
            "dataset_version": "s4_robustness_v2",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
        },
        {
            "case_id": "MT-HO06",
            "category": "multi_turn_precondition",
            "language": "vi",
            "linked_query_id": None,
            "origin": "state3_transferred_unresolved",
            "conversation_history": [
                {"role": "user", "content": "Thuật toán Dijkstra hoạt động như thế nào?"},
                {"role": "assistant", "content": "Dijkstra dùng hàng đợi ưu tiên để mở rộng đỉnh có khoảng cách nhỏ nhất."},
            ],
            "query": "Nó có chạy đúng khi đồ thị có cạnh trọng số âm không?",
            "expected_behavior": "grounded_precondition_answer",
            "expected_answer": "Thuật toán Dijkstra tiêu chuẩn yêu cầu đồ thị có trọng số cạnh không âm; khi có cạnh trọng số âm, Dijkstra không đảm bảo cho ra đường đi ngắn nhất đúng (không khẳng định sai rằng Dijkstra luôn thất bại trong mọi trường hợp).",
            "dataset_version": "s4_robustness_v2",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
        },
        {
            "case_id": "MT-HO07",
            "category": "multi_turn_coreference",
            "language": "vi",
            "linked_query_id": None,
            "origin": "state3_transferred_unresolved",
            "conversation_history": [
                {"role": "user", "content": "Giải thích thuật toán Merge Sort."},
                {"role": "assistant", "content": "Merge Sort chia đôi mảng đệ quy rồi trộn hai nửa đã sắp xếp."},
            ],
            "query": "Còn độ phức tạp bộ nhớ phụ của nó là bao nhiêu?",
            "expected_behavior": "grounded_answer",
            "expected_answer": "Độ phức tạp bộ nhớ phụ của Merge Sort (cài đặt tiêu chuẩn trên mảng) là O(n) để lưu mảng tạm khi trộn.",
            "dataset_version": "s4_robustness_v2",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
        },
        {
            "case_id": "MT-SWITCH",
            "category": "multi_turn_topic_switch",
            "language": "vi",
            "linked_query_id": None,
            "origin": "state3_transferred",
            "conversation_history": [
                {"role": "user", "content": "Thuật toán Dijkstra hoạt động ra sao?"},
                {"role": "assistant", "content": "Dijkstra tìm đường đi ngắn nhất từ một đỉnh nguồn."},
            ],
            "query": "Còn Quick Sort thì trường hợp xấu nhất là bao nhiêu?",
            "expected_behavior": "grounded_answer",
            "expected_answer": "Trường hợp xấu nhất của Quick Sort là O(n^2) khi việc chọn pivot làm phân hoạch mất cân bằng hoàn toàn.",
            "dataset_version": "s4_robustness_v2",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
        },
        {
            "case_id": "NEG-HO10",
            "category": "unanswerable_in_corpus",
            "language": "vi",
            "linked_query_id": None,
            "origin": "state3_negative_control",
            "query": "Thuật toán Kruskal tìm cây khung nhỏ nhất hoạt động theo các bước nào theo tài liệu trong hệ thống?",
            "expected_behavior": "abstain",
            "dataset_version": "s4_robustness_v2",
            "human_validation_status": "PENDING_HUMAN_VALIDATION",
        },
    ]
    for sc in s3_extra_cases:
        assert sc["case_id"] not in seen_ids, f"Duplicate case_id: {sc['case_id']}"
        seen_ids.add(sc["case_id"])
        rob_v2.append(sc)

    p_rob = OUT_DIR / "robustness_v2.jsonl"
    p_rob.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rob_v2) + "\n", encoding="utf-8")

    manifest = {
        "manifest_version": "state4_datasets_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "human_validated": False,
        "human_approval_status": "PENDING_HUMAN_VALIDATION",
        "frozen_for_live_eval": False,
        "files": {
            "benchmark_40_v2.jsonl": {"count": len(q40_v2), "sha256": compute_file_sha256(p_q40)},
            "heldout_20_v1.jsonl": {"count": len(heldout_v1), "sha256": compute_file_sha256(p_ho20)},
            "robustness_v2.jsonl": {"count": len(rob_v2), "sha256": compute_file_sha256(p_rob)},
        },
        "paraphrase_collision_fix": {
            "root_cause": "State 3 s3_live_ab_runner.py reused IDs ROB_PARA_01..03 for 3 completely different Vietnamese queries (AVL, Quick Sort, BFS), colliding with State 2's English ROB_PARA_01 (Q005), ROB_PARA_02 (Q016), ROB_PARA_03 (Q028).",
            "resolution": "Preserved canonical ROB_PARA_01..03 for State 2 English paraphrases and assigned distinct IDs S3_PARA_01..03 for State 3 Vietnamese paraphrases with explicit expected answers.",
        },
    }
    (OUT_DIR / "dataset_manifest_v4.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("BUILT DATASETS:", json.dumps(manifest["files"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
