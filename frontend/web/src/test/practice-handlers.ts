import { http, HttpResponse } from "msw";
import type {
  Difficulty,
  ProblemDetail,
  ProblemListItem,
  ProblemTopic,
  TopicSummary,
} from "@/types/practice";

const TOPIC_LABELS: Record<string, string> = {
  array: "Array",
  bfs: "BFS",
  dfs: "DFS",
  "dynamic-programming": "Dynamic Programming",
  graph: "Graph",
  "hash-table": "Hash Table",
  searching: "Searching",
  sorting: "Sorting",
  stack: "Stack",
  string: "String",
  tree: "Tree",
};

function makeTopics(slugs: string[]): ProblemTopic[] {
  return [...slugs]
    .sort((a, b) => a.localeCompare(b))
    .map((slug) => ({ slug, label: TOPIC_LABELS[slug] ?? slug }));
}

function makeCppStarters(cppSource: string, pythonSource: string): ProblemDetail["languages"] {
  return [
    { language: "cpp17", source_code: cppSource },
    { language: "python3", source_code: pythonSource },
  ];
}

export const PRACTICE_MOCK_PROBLEMS: ProblemDetail[] = [
  {
    id: "00000000-0000-4000-8000-000000000001",
    version_id: "10000000-0000-4000-8000-000000000001",
    version: 1,
    slug: "two-sum",
    title: "Two Sum",
    difficulty: "easy",
    topics: makeTopics(["array", "hash-table"]),
    description_md:
      "Một thiết bị ghi lại các mức thay đổi năng lượng theo thứ tự thời gian. Hãy tìm hai lần ghi khác nhau sao cho tổng của chúng đúng bằng `target`.",
    input_md: "Dòng đầu gồm hai số nguyên $n$ và $target$. Dòng thứ hai gồm $n$ số nguyên.",
    output_md: "In hai chỉ số $i$ và $j$, tính từ 0, với $i < j$ và $a[i] + a[j] = target$.",
    constraints_md: "- $2 \\le n \\le 100\\,000$.\n- Chính xác một cặp chỉ số hợp lệ.",
    cpu_limit_ms: 2000,
    memory_limit_kib: 262144,
    languages: makeCppStarters(
      "#include <iostream>\n#include <vector>\n\nint main() {\n    // TODO: C++ Two Sum\n    return 0;\n}\n",
      "def solve(values, target):\n    # TODO: Python Two Sum\n    return (-1, -1)\n",
    ),
    examples: [
      {
        position: 1,
        stdin: "4 5\n4 8 -1 6\n",
        expected_stdout: "2 3\n",
        explanation_md: "Hai giá trị tại vị trí **2** và **3** là `-1` và `6`.",
      },
      {
        position: 2,
        stdin: "2 6\n3 3\n",
        expected_stdout: "0 1\n",
        explanation_md: "Hai giá trị bằng nhau ở hai chỉ số khác nhau.",
      },
    ],
  },
  {
    id: "00000000-0000-4000-8000-000000000002",
    version_id: "10000000-0000-4000-8000-000000000002",
    version: 1,
    slug: "binary-search",
    title: "Binary Search",
    difficulty: "easy",
    topics: makeTopics(["searching", "array"]),
    description_md: "Tìm vị trí xuất hiện đầu tiên của `target` trong dãy tăng không giảm.",
    input_md: "Dòng đầu gồm `n` và `target`. Dòng tiếp theo gồm `n` số nguyên.",
    output_md: "In chỉ số đầu tiên tính từ 0, hoặc `-1` nếu không tìm thấy.",
    constraints_md: "- 0 <= n <= 100 000.",
    cpu_limit_ms: 2000,
    memory_limit_kib: 262144,
    languages: makeCppStarters(
      "#include <iostream>\nint main() { return 0; }\n",
      "def solve(values, target):\n    return -1\n",
    ),
    examples: [
      {
        position: 1,
        stdin: "5 2\n-4 2 2 2 7\n",
        expected_stdout: "1\n",
        explanation_md: "Vị trí đầu tiên của 2 là 1.",
      },
      {
        position: 2,
        stdin: "0 20\n\n",
        expected_stdout: "-1\n",
        explanation_md: null,
      },
    ],
  },
  {
    id: "00000000-0000-4000-8000-000000000003",
    version_id: "10000000-0000-4000-8000-000000000003",
    version: 1,
    slug: "valid-parentheses",
    title: "Valid Parentheses",
    difficulty: "easy",
    topics: makeTopics(["stack", "string"]),
    description_md: "Kiểm tra tính hợp lệ của chuỗi dấu ngoặc `()[]{}`.",
    input_md: "Một dòng chứa chuỗi `s` (có thể rỗng).",
    output_md: "In `YES` nếu hợp lệ, ngược lại in `NO`.",
    constraints_md: "- 0 <= |s| <= 200 000.",
    cpu_limit_ms: 2000,
    memory_limit_kib: 262144,
    languages: makeCppStarters(
      "#include <iostream>\n#include <string>\nint main() { return 0; }\n",
      "def solve(value):\n    return True\n",
    ),
    examples: [
      {
        position: 1,
        stdin: "{[()]}\n",
        expected_stdout: "YES\n",
        explanation_md: "Ba nhóm ngoặc lồng hợp lệ.",
      },
      {
        position: 2,
        stdin: "\n",
        expected_stdout: "YES\n",
        explanation_md: "Chuỗi rỗng hợp lệ.",
      },
    ],
  },
  {
    id: "00000000-0000-4000-8000-000000000004",
    version_id: "10000000-0000-4000-8000-000000000004",
    version: 1,
    slug: "maximum-subarray",
    title: "Maximum Subarray",
    difficulty: "medium",
    topics: makeTopics(["array", "dynamic-programming"]),
    description_md: "Tìm tổng lớn nhất của một đoạn con liên tiếp không rỗng.",
    input_md: "Dòng đầu là `n`, dòng sau gồm `n` số nguyên.",
    output_md: "In tổng lớn nhất.",
    constraints_md: "- 1 <= n <= 100 000.",
    cpu_limit_ms: 2000,
    memory_limit_kib: 262144,
    languages: makeCppStarters(
      "#include <iostream>\nint main() { return 0; }\n",
      "def solve(values):\n    return 0\n",
    ),
    examples: [
      {
        position: 1,
        stdin: "5\n-5 4 -1 7 -8\n",
        expected_stdout: "10\n",
        explanation_md: "Đoạn `[4, -1, 7]` có tổng 10.",
      },
    ],
  },
  {
    id: "00000000-0000-4000-8000-000000000005",
    version_id: "10000000-0000-4000-8000-000000000005",
    version: 1,
    slug: "binary-tree-inorder-traversal",
    title: "Binary Tree Inorder Traversal",
    difficulty: "easy",
    topics: makeTopics(["tree", "dfs"]),
    description_md: "Khôi phục dãy giá trị duyệt inorder của cây nhị phân.",
    input_md: "Dòng đầu là `n`, tiếp theo `n` dòng mô tả các nút.",
    output_md: "In các giá trị theo thứ tự inorder.",
    constraints_md: "- 0 <= n <= 100 000.",
    cpu_limit_ms: 2000,
    memory_limit_kib: 262144,
    languages: makeCppStarters(
      "#include <iostream>\nint main() { return 0; }\n",
      "def solve(nodes):\n    return []\n",
    ),
    examples: [
      {
        position: 1,
        stdin: "0\n",
        expected_stdout: "\n",
        explanation_md: "Cây trống.",
      },
    ],
  },
  {
    id: "00000000-0000-4000-8000-000000000006",
    version_id: "10000000-0000-4000-8000-000000000006",
    version: 1,
    slug: "number-of-islands",
    title: "Number of Islands",
    difficulty: "medium",
    topics: makeTopics(["graph", "bfs", "dfs"]),
    description_md: "Đếm số thành phần đất liền theo 4 hướng trên lưới.",
    input_md: "Dòng đầu là `r` và `c`, tiếp theo `r` dòng lưới.",
    output_md: "In số đảo.",
    constraints_md: "- 0 <= r, c <= 500.",
    cpu_limit_ms: 3000,
    memory_limit_kib: 262144,
    languages: makeCppStarters(
      "#include <iostream>\nint main() { return 0; }\n",
      "def solve(grid):\n    return 0\n",
    ),
    examples: [
      {
        position: 1,
        stdin: "3 3\n110\n010\n001\n",
        expected_stdout: "2\n",
        explanation_md: "Có 2 đảo riêng biệt.",
      },
    ],
  },
  {
    id: "00000000-0000-4000-8000-000000000007",
    version_id: "10000000-0000-4000-8000-000000000007",
    version: 1,
    slug: "coin-change",
    title: "Coin Change",
    difficulty: "medium",
    topics: makeTopics(["dynamic-programming"]),
    description_md: "Tìm số đồng xu ít nhất để tạo đúng số tiền `amount`.",
    input_md: "Dòng đầu gồm `n` và `amount`, dòng sau là `n` mệnh giá.",
    output_md: "In số đồng xu ít nhất hoặc `-1`.",
    constraints_md: "- 0 <= n <= 100; 0 <= amount <= 10 000.",
    cpu_limit_ms: 2000,
    memory_limit_kib: 262144,
    languages: makeCppStarters(
      "#include <iostream>\nint main() { return 0; }\n",
      "def solve(coins, amount):\n    return -1\n",
    ),
    examples: [
      {
        position: 1,
        stdin: "3 6\n1 3 4\n",
        expected_stdout: "2\n",
        explanation_md: "Hai đồng mệnh giá 3.",
      },
    ],
  },
  {
    id: "00000000-0000-4000-8000-000000000008",
    version_id: "10000000-0000-4000-8000-000000000008",
    version: 1,
    slug: "merge-intervals",
    title: "Merge Intervals",
    difficulty: "medium",
    topics: makeTopics(["sorting", "array"]),
    description_md: "Gộp các khoảng đóng chồng lấn và in các khoảng rời nhau tăng dần.",
    input_md: "Dòng đầu là `n`, tiếp theo `n` dòng `l r`.",
    output_md: "In `k` và `k` dòng khoảng sau gộp.",
    constraints_md: "- 0 <= n <= 100 000.",
    cpu_limit_ms: 2000,
    memory_limit_kib: 262144,
    languages: makeCppStarters(
      "#include <iostream>\nint main() { return 0; }\n",
      "def solve(intervals):\n    return []\n",
    ),
    examples: [
      {
        position: 1,
        stdin: "3\n8 9\n2 5\n4 7\n",
        expected_stdout: "2\n2 7\n8 9\n",
        explanation_md: "Gộp [2, 5] và [4, 7] thành [2, 7].",
      },
    ],
  },
];

export function computeMockTopics(problems: ProblemDetail[] = PRACTICE_MOCK_PROBLEMS): TopicSummary[] {
  const counts = new Map<string, TopicSummary>();
  for (const problem of problems) {
    for (const topic of problem.topics) {
      const existing = counts.get(topic.slug);
      if (existing) {
        existing.problem_count += 1;
      } else {
        counts.set(topic.slug, { slug: topic.slug, label: topic.label, problem_count: 1 });
      }
    }
  }
  return Array.from(counts.values()).sort((a, b) => a.slug.localeCompare(b.slug));
}

export const practiceFailure = (status: number, code: string, message = "Practice error") =>
  HttpResponse.json(
    { detail: { code, message } },
    { status, headers: { "Cache-Control": "private, no-store" } },
  );

function isJwtBearer(header: string | null): boolean {
  if (!header || !header.startsWith("Bearer ")) return false;
  const token = header.slice("Bearer ".length).trim();
  return /^[\w-]+\.[\w-]+\.[\w-]+$/.test(token);
}

const VALID_DIFFICULTIES = new Set<Difficulty>(["easy", "medium", "hard"]);
const TOPIC_SLUG_RE = /^[a-z0-9]+(-[a-z0-9]+)*$/;

export function createPracticeHandlers(problems: ProblemDetail[] = PRACTICE_MOCK_PROBLEMS) {
  return [
    http.get(/\/api\/practice\/execution-capabilities$/, ({ request }) =>
      isJwtBearer(request.headers.get("Authorization"))
        ? HttpResponse.json({ ready: false, languages: ["python3", "cpp17"] })
        : practiceFailure(401, "invalid_access_token", "Invalid access token."),
    ),
    http.get(/\/api\/practice\/topics$/, ({ request }) => {
      if (!isJwtBearer(request.headers.get("Authorization"))) {
        return practiceFailure(401, "invalid_access_token", "Invalid access token.");
      }
      return HttpResponse.json(computeMockTopics(problems), {
        headers: { "Cache-Control": "private, no-store" },
      });
    }),

    http.get(/\/api\/practice\/problems$/, ({ request }) => {
      if (!isJwtBearer(request.headers.get("Authorization"))) {
        return practiceFailure(401, "invalid_access_token", "Invalid access token.");
      }
      const url = new URL(request.url);
      const qRaw = url.searchParams.get("q");
      const difficulty = url.searchParams.get("difficulty");
      const topic = url.searchParams.get("topic");
      const pageRaw = url.searchParams.get("page") ?? "1";
      const pageSizeRaw = url.searchParams.get("page_size") ?? "20";

      const page = Number(pageRaw);
      const pageSize = Number(pageSizeRaw);
      if (
        !Number.isInteger(page) ||
        page < 1 ||
        !Number.isInteger(pageSize) ||
        pageSize < 1 ||
        pageSize > 50 ||
        (difficulty !== null && !VALID_DIFFICULTIES.has(difficulty as Difficulty)) ||
        (topic !== null && (!TOPIC_SLUG_RE.test(topic) || topic.length > 64)) ||
        (qRaw !== null && (qRaw.trim().length > 100 || qRaw.includes("\x00")))
      ) {
        return practiceFailure(422, "invalid_input", "Practice request is invalid.");
      }

      const q = qRaw?.trim().toLowerCase() ?? "";
      const filtered = problems
        .filter((item) => (!difficulty ? true : item.difficulty === difficulty))
        .filter((item) => (!topic ? true : item.topics.some((t) => t.slug === topic)))
        .filter((item) =>
          !q
            ? true
            : item.title.toLowerCase().includes(q) || item.slug.toLowerCase().includes(q),
        )
        .sort((a, b) => a.title.localeCompare(b.title) || a.slug.localeCompare(b.slug));

      const offset = (page - 1) * pageSize;
      const items: ProblemListItem[] = filtered.slice(offset, offset + pageSize).map((item) => ({
        id: item.id,
        slug: item.slug,
        title: item.title,
        difficulty: item.difficulty,
        topics: item.topics,
      }));

      return HttpResponse.json(
        {
          items,
          total: filtered.length,
          page,
          page_size: pageSize,
        },
        { headers: { "Cache-Control": "private, no-store" } },
      );
    }),

    http.get(/\/api\/practice\/problems\/([^/?]+)$/, ({ request }) => {
      if (!isJwtBearer(request.headers.get("Authorization"))) {
        return practiceFailure(401, "invalid_access_token", "Invalid access token.");
      }
      const pathname = new URL(request.url).pathname;
      const slug = decodeURIComponent(pathname.split("/").pop() ?? "");
      const found = problems.find((item) => item.slug === slug);
      if (!found) {
        return practiceFailure(404, "problem_not_found", "Practice problem was not found.");
      }
      return HttpResponse.json(found, {
        headers: { "Cache-Control": "private, no-store" },
      });
    }),
  ];
}

export const practiceHandlers = createPracticeHandlers();
