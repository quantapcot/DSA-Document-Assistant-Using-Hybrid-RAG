import type {
  Citation,
  ConceptRecord,
  DocumentRecord,
  QuizQuestion,
  RoadmapItem,
} from "@/types/api";

export const INITIAL_MOCK_DOCUMENTS: DocumentRecord[] = [
  {
    document_id: "doc_avl_bst_001",
    filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
    chunk_count: 18,
    page_count: 24,
    file_type: "pdf",
    size_kb: 842.5,
    uploaded_at: "2026-12-05T08:30:00+00:00",
  },
  {
    document_id: "doc_graph_shortest_002",
    filename: "02_Do_Thi_BFS_DFS_Dijkstra.docx",
    chunk_count: 14,
    page_count: 16,
    file_type: "docx",
    size_kb: 416.2,
    uploaded_at: "2026-12-05T08:35:00+00:00",
  },
];

export const MOCK_CITATIONS_AVL: Citation[] = [
  {
    filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
    page: 12,
    section: "4.2 Cây cân bằng AVL",
    snippet:
      "Cây AVL là cây nhị phân tìm kiếm tự cân bằng trong đó hiệu chiều cao giữa cây con trái và cây con phải (hệ số cân bằng) tại mọi nút thuộc {-1, 0, 1}.",
    label: 1,
  },
  {
    filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
    page: 15,
    section: "4.3 Phép quay LL, RR, LR, RL",
    snippet:
      "Nhờ duy trì chiều cao O(log n), các thao tác tìm kiếm, chèn và xóa trên cây AVL đều có độ phức tạp thời gian trường hợp xấu nhất là O(log n).",
    label: 2,
  },
];

export const MOCK_CITATIONS_GRAPH: Citation[] = [
  {
    filename: "02_Do_Thi_BFS_DFS_Dijkstra.docx",
    page: 7,
    section: "3.1 Thuật toán Dijkstra",
    snippet:
      "Thuật toán Dijkstra sử dụng hàng đợi ưu tiên (Priority Queue) để tìm đường đi ngắn nhất từ một đỉnh nguồn trên đồ thị có trọng số cạnh không âm.",
    label: 1,
  },
  {
    filename: "02_Do_Thi_BFS_DFS_Dijkstra.docx",
    page: 9,
    section: "3.2 Phân tích độ phức tạp Dijkstra",
    snippet:
      "Khi cài đặt bằng Binary Heap với danh sách kề, thuật toán Dijkstra chạy trong thời gian O((V + E) log V). Tài liệu không đảm bảo tính đúng đắn khi có cạnh trọng số âm.",
    label: 2,
  },
];

export const MOCK_CITATIONS_SORT: Citation[] = [
  {
    filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
    page: 22,
    section: "Phụ lục: Ôn tập độ phức tạp",
    snippet:
      "Merge Sort chia mảng thành hai nửa và trộn tuyến tính với công thức truy hồi T(n) = 2T(n/2) + O(n), luôn đạt O(n log n) trong mọi trường hợp.",
    label: 1,
  },
];

export function createSeedConcepts(workspaceId: string, corpusId: string): ConceptRecord[] {
  return [
    {
      canonical_id: "binary_search_tree",
      name: "Binary Search Tree",
      aliases: ["bst", "cây nhị phân tìm kiếm", "cây tìm kiếm nhị phân"],
      category: "Trees & Heaps",
      workspace_id: workspaceId,
      corpus_id: corpusId,
      document_id: "doc_avl_bst_001",
      filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
      sources: [
        {
          chunk_id: "chunk_bst_1",
          filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
          page: 4,
          section: "4.1 Cây nhị phân tìm kiếm (BST)",
          snippet:
            "Mọi khóa ở cây con trái đều nhỏ hơn khóa nút gốc và mọi khóa ở cây con phải đều lớn hơn khóa nút gốc. Duyệt Inorder (LNR) cho dãy khóa tăng dần.",
        },
        {
          chunk_id: "chunk_bst_2",
          filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
          page: 7,
          section: "4.1.2 Độ phức tạp BST",
          snippet:
            "Tìm kiếm trên BST cân bằng tốn O(log n), nhưng trường hợp xấu nhất khi cây suy biến thành danh sách liên kết sẽ tốn O(n).",
        },
      ],
      evidence_status: "supported",
      extraction_method: "hybrid",
      fingerprint: "fp-seed-v1",
    },
    {
      canonical_id: "avl",
      name: "AVL",
      aliases: ["cây avl", "avl tree", "avl trees"],
      category: "Trees & Heaps",
      workspace_id: workspaceId,
      corpus_id: corpusId,
      document_id: "doc_avl_bst_001",
      filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
      sources: [
        {
          chunk_id: "chunk_avl_1",
          filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
          page: 12,
          section: "4.2 Cây cân bằng AVL",
          snippet:
            "Cây AVL kiểm soát hệ số cân bằng bf = height(left) - height(right) trong tập {-1, 0, 1} nhờ 4 phép quay LL, RR, LR, RL.",
        },
        {
          chunk_id: "chunk_avl_2",
          filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
          page: 15,
          section: "4.3 Phân tích thao tác AVL",
          snippet:
            "Chiều cao của cây AVL với n nút luôn bị chặn bởi O(log n), do đó tìm kiếm, chèn và xóa đều đạt O(log n).",
        },
      ],
      evidence_status: "supported",
      extraction_method: "heading",
      fingerprint: "fp-seed-v1",
    },
    {
      canonical_id: "dijkstra",
      name: "Dijkstra",
      aliases: ["thuật toán dijkstra", "dijkstra algorithm"],
      category: "Graphs",
      workspace_id: workspaceId,
      corpus_id: corpusId,
      document_id: "doc_graph_shortest_002",
      filename: "02_Do_Thi_BFS_DFS_Dijkstra.docx",
      sources: [
        {
          chunk_id: "chunk_dij_1",
          filename: "02_Do_Thi_BFS_DFS_Dijkstra.docx",
          page: 7,
          section: "3.1 Thuật toán Dijkstra",
          snippet:
            "Dijkstra dùng tham lam kết hợp Priority Queue để cập nhật khoảng cách ngắn nhất trên đồ thị có trọng số không âm.",
        },
      ],
      evidence_status: "supported",
      extraction_method: "hybrid",
      fingerprint: "fp-seed-v1",
    },
    {
      canonical_id: "bfs",
      name: "BFS",
      aliases: ["breadth first search", "duyệt theo chiều rộng"],
      category: "Graphs",
      workspace_id: workspaceId,
      corpus_id: corpusId,
      document_id: "doc_graph_shortest_002",
      filename: "02_Do_Thi_BFS_DFS_Dijkstra.docx",
      sources: [
        {
          chunk_id: "chunk_bfs_1",
          filename: "02_Do_Thi_BFS_DFS_Dijkstra.docx",
          page: 3,
          section: "2.1 Duyệt theo chiều rộng (BFS)",
          snippet:
            "BFS sử dụng hàng đợi FIFO để thăm các đỉnh theo từng lớp khoảng cách tính từ đỉnh xuất phát, độ phức tạp O(V + E).",
        },
      ],
      evidence_status: "supported",
      extraction_method: "rule",
      fingerprint: "fp-seed-v1",
    },
    {
      canonical_id: "red_black_tree",
      name: "red black tree",
      aliases: ["cây đỏ đen", "red black trees"],
      category: "Trees & Heaps",
      workspace_id: workspaceId,
      corpus_id: corpusId,
      document_id: "doc_avl_bst_001",
      filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
      sources: [
        {
          chunk_id: "chunk_rbt_1",
          filename: "01_Cay_Tim_Kiem_AVL_BST.pdf",
          page: 2,
          section: "Mục lục",
          snippet: "Chương 4.4 Giới thiệu cây đỏ đen (Red-Black Tree) ............ 20 (xem thêm ở tài liệu tham khảo)",
        },
      ],
      evidence_status: "mentioned_only",
      extraction_method: "toc",
      fingerprint: "fp-seed-v1",
    },
    {
      canonical_id: "bellman_ford",
      name: "Bellman Ford",
      aliases: ["bellman ford algorithm"],
      category: "Graphs",
      workspace_id: workspaceId,
      corpus_id: corpusId,
      document_id: "doc_graph_shortest_002",
      filename: "02_Do_Thi_BFS_DFS_Dijkstra.docx",
      sources: [
        {
          chunk_id: "chunk_bf_1",
          filename: "02_Do_Thi_BFS_DFS_Dijkstra.docx",
          page: 10,
          section: "3.3 Ghi chú mở rộng",
          snippet: "Khi đồ thị có cạnh trọng số âm, có thể tham khảo thêm thuật toán Bellman-Ford ở chương sau.",
        },
      ],
      evidence_status: "mentioned_only",
      extraction_method: "rule",
      fingerprint: "fp-seed-v1",
    },
    {
      canonical_id: "priority_queue",
      name: "Priority Queue",
      aliases: ["hàng đợi ưu tiên"],
      category: "Trees & Heaps",
      workspace_id: workspaceId,
      corpus_id: corpusId,
      document_id: "doc_graph_shortest_002",
      filename: "02_Do_Thi_BFS_DFS_Dijkstra.docx",
      sources: [
        {
          chunk_id: "chunk_pq_1",
          filename: "02_Do_Thi_BFS_DFS_Dijkstra.docx",
          page: 8,
          section: "3.1 Thuật toán Dijkstra",
          snippet: "Hàng đợi ưu tiên hỗ trợ trích xuất đỉnh có nhãn đường đi nhỏ nhất.",
        },
      ],
      evidence_status: "uncertain",
      extraction_method: "rule",
      fingerprint: "fp-seed-v1",
    },
  ];
}

export const MOCK_QUIZ_QUESTIONS_AVL: QuizQuestion[] = [
  {
    topic: "AVL",
    question: "Điều kiện nào phải thỏa mãn tại mọi nút trong một cây nhị phân tìm kiếm cân bằng AVL?",
    options: [
      "Hiệu chiều cao giữa cây con trái và cây con phải nằm trong tập {-1, 0, 1}",
      "Mọi nút lá phải nằm trên cùng một mức chiều sâu",
      "Số lượng nút ở cây con trái luôn bằng số lượng nút ở cây con phải",
      "Chiều cao cây luôn nhỏ hơn hoặc bằng log2(n) làm tròn xuống",
    ],
    correct_index: 0,
    explanation:
      "Theo định nghĩa cây AVL, hệ số cân bằng bf(u) = height(left) - height(right) tại mọi nút u phải thuộc {-1, 0, 1}.",
    sources: [1],
    evidence: [MOCK_CITATIONS_AVL[0]],
  },
  {
    topic: "AVL",
    question: "Độ phức tạp thời gian trường hợp xấu nhất của thao tác tìm kiếm một khóa trên cây AVL có n nút là bao nhiêu?",
    options: ["O(1)", "O(log n)", "O(n)", "O(n log n)"],
    correct_index: 1,
    explanation:
      "Do chiều cao cây AVL được giữ ở mức O(log n) sau mỗi lần chèn/xóa, thao tác tìm kiếm luôn mất O(log n) ngay cả trong trường hợp xấu nhất.",
    sources: [2],
    evidence: [MOCK_CITATIONS_AVL[1]],
  },
  {
    topic: "AVL",
    question: "Khi chèn một nút mới vào cây con phải của cây con trái làm mất cân bằng kiểu Left-Right (LR) tại nút z, cần thực hiện phép biến đổi nào?",
    options: [
      "Quay đơn phải tại z",
      "Quay đơn trái tại z",
      "Quay trái tại nút con trái của z, sau đó quay phải tại z",
      "Quay phải tại nút con phải của z, sau đó quay trái tại z",
    ],
    correct_index: 2,
    explanation:
      "Mất cân bằng kiểu Left-Right (LR) được xử lý bằng phép quay kép: quay trái ở nút con trái để đưa về dạng LL, rồi quay phải tại nút mất cân bằng z.",
    sources: [2],
    evidence: [MOCK_CITATIONS_AVL[1]],
  },
  {
    topic: "AVL",
    question: "Nếu chèn lần lượt các khóa [10, 20, 30] vào cây AVL ban đầu rỗng, nút gốc của cây sau khi tự cân bằng sẽ mang giá trị nào?",
    options: ["10", "20", "30", "Không xác định vì chưa chỉ rõ thứ tự duyệt"],
    correct_index: 1,
    explanation:
      "Khi chèn 10 -> 20 -> 30, cây lệch phải (RR) tại nút 10. Phép quay đơn trái tại 10 đưa khóa 20 lên làm gốc với con trái 10 và con phải 30.",
    sources: [1, 2],
    evidence: MOCK_CITATIONS_AVL,
  },
  {
    topic: "AVL",
    question: "Ưu điểm chính của cây AVL so với cây nhị phân tìm kiếm (BST) thông thường là gì?",
    options: [
      "Không cần so sánh khóa khi chèn phần tử mới",
      "Tránh hiện tượng suy biến thành danh sách liên kết O(n) khi dữ liệu chèn có thứ tự",
      "Giảm bộ nhớ lưu trữ xuống một nửa do không dùng con trỏ",
      "Cho phép lưu trữ khóa trùng lặp mà không cần xử lý thêm",
    ],
    correct_index: 1,
    explanation:
      "BST thông thường có thể suy biến thành chuỗi dài O(n) nếu chèn dãy khóa đã sắp xếp. Cây AVL tự động quay để đảm bảo chiều cao O(log n).",
    sources: [1, 2],
    evidence: MOCK_CITATIONS_AVL,
  },
];

export const MOCK_QUIZ_QUESTIONS_GRAPH: QuizQuestion[] = [
  {
    topic: "Dijkstra",
    question: "Thuật toán Dijkstra yêu cầu điều kiện nào đối với trọng số các cạnh của đồ thị để bảo đảm kết quả đúng?",
    options: [
      "Mọi cạnh đều phải có trọng số bằng 1",
      "Các cạnh phải có trọng số không âm",
      "Đồ thị không được có chu trình bất kỳ",
      "Đồ thị bắt buộc phải là đồ thị vô hướng đầy đủ",
    ],
    correct_index: 1,
    explanation:
      "Thuật toán Dijkstra áp dụng chiến lược tham lam dựa trên giả thiết đường đi khi mở rộng thêm cạnh không bao giờ ngắn đi, nên yêu cầu trọng số cạnh không âm.",
    sources: [1],
    evidence: [MOCK_CITATIONS_GRAPH[0]],
  },
  {
    topic: "Dijkstra",
    question: "Cấu trúc dữ liệu nào thường được sử dụng trong thuật toán Dijkstra để chọn nhanh đỉnh chưa thăm có khoảng cách nhỏ nhất?",
    options: [
      "Ngăn xếp (Stack)",
      "Hàng đợi ưu tiên (Priority Queue / Min-Heap)",
      "Bảng băm (Hash Table)",
      "Danh sách liên kết đơn không sắp xếp",
    ],
    correct_index: 1,
    explanation:
      "Priority Queue (thường cài đặt bằng Min-Heap) giúp lấy đỉnh có giá trị dist nhỏ nhất và cập nhật khóa hiệu quả.",
    sources: [1, 2],
    evidence: MOCK_CITATIONS_GRAPH,
  },
  {
    topic: "Dijkstra",
    question: "Khi cài đặt thuật toán Dijkstra bằng Binary Heap và danh sách kề trên đồ thị có V đỉnh, E cạnh, độ phức tạp thời gian là bao nhiêu?",
    options: ["O(V + E)", "O((V + E) log V)", "O(V^3)", "O(E^2)"],
    correct_index: 1,
    explanation:
      "Mỗi đỉnh được trích xuất tối đa một lần và mỗi cạnh thực hiện thao tác giảm khóa trên Binary Heap mất O(log V), tổng cộng O((V + E) log V).",
    sources: [2],
    evidence: [MOCK_CITATIONS_GRAPH[1]],
  },
];

export const MOCK_ROADMAP_TREE: RoadmapItem[] = [
  {
    id: "step-bst",
    title: "Binary Search Tree (BST)",
    objective: "Nắm vững tính chất sắp xếp khóa và các phép duyệt Inorder, Preorder, Postorder trên BST.",
    key_knowledge: [
      "Tính chất bất biến: khóa con trái < khóa gốc < khóa con phải.",
      "Duyệt Inorder (LNR) trên BST luôn cho dãy khóa tăng dần.",
      "Độ phức tạp trung bình O(log n), xấu nhất O(n) khi cây suy biến.",
    ],
    sources: [1],
    support_quote: "Mọi khóa ở cây con trái đều nhỏ hơn khóa nút gốc và mọi khóa ở cây con phải đều lớn hơn khóa nút gốc.",
    prerequisites: [],
  },
  {
    id: "step-avl",
    title: "Cây cân bằng AVL",
    objective: "Hiểu cơ chế tự cân bằng chiều cao bằng hệ số cân bằng và 4 phép quay cơ bản.",
    key_knowledge: [
      "Hệ số cân bằng tại mọi nút thuộc {-1, 0, 1}.",
      "Xử lý mất cân bằng bằng phép quay đơn (LL, RR) và quay kép (LR, RL).",
      "Bảo đảm thời gian tìm kiếm, chèn, xóa trong trường hợp xấu nhất là O(log n).",
    ],
    sources: [2],
    support_quote: "Nhờ duy trì chiều cao O(log n), các thao tác tìm kiếm, chèn và xóa trên cây AVL đều có độ phức tạp O(log n).",
    prerequisites: ["step-bst"],
  },
];
