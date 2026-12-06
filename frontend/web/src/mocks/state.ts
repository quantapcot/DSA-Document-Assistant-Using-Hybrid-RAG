import type { ConceptRecord, DocumentRecord, SessionResponse } from "@/types/api";
import { createSeedConcepts, INITIAL_MOCK_DOCUMENTS } from "@/mocks/fixtures";

export interface MockSessionStore {
  session: SessionResponse;
  documents: DocumentRecord[];
  concepts: ConceptRecord[];
  expired: boolean;
  deleted: boolean;
}

export interface MockGlobalConfig {
  forceHealthDown: boolean;
  forceNotReady: boolean;
  artificialDelayMs: number;
}

const MOCK_STORAGE_KEY = "dsa_mock_msw_state_v1";

function shouldPersistInBrowser(): boolean {
  return typeof window !== "undefined" && import.meta.env.MODE !== "test";
}

let sessionCounter = 0;
const sessions = new Map<string, MockSessionStore>();
let hydrated = false;

function persistMockState(): void {
  if (!shouldPersistInBrowser()) return;
  try {
    const entries = Array.from(sessions.entries());
    window.sessionStorage.setItem(
      MOCK_STORAGE_KEY,
      JSON.stringify({ sessionCounter, entries }),
    );
  } catch {
    // Ignore storage errors
  }
}

function hydrateMockState(): void {
  if (hydrated || !shouldPersistInBrowser()) return;
  hydrated = true;
  try {
    const raw = window.sessionStorage.getItem(MOCK_STORAGE_KEY);
    if (!raw) return;
    const parsed = JSON.parse(raw) as {
      sessionCounter?: number;
      entries?: Array<[string, MockSessionStore]>;
    };
    if (typeof parsed.sessionCounter === "number") {
      sessionCounter = parsed.sessionCounter;
    }
    if (Array.isArray(parsed.entries)) {
      sessions.clear();
      for (const [tok, store] of parsed.entries) {
        sessions.set(tok, store);
      }
    }
  } catch {
    // Ignore corrupted mock state
  }
}

export const mockConfig: MockGlobalConfig = {
  forceHealthDown: false,
  forceNotReady: false,
  artificialDelayMs: 120,
};

export function resetMockBackend(options?: { seedFirstSession?: boolean }): void {
  sessions.clear();
  sessionCounter = 0;
  hydrated = false;
  if (typeof window !== "undefined") {
    try {
      window.sessionStorage.removeItem(MOCK_STORAGE_KEY);
    } catch {
      // Ignore
    }
  }
  mockConfig.forceHealthDown = false;
  mockConfig.forceNotReady = false;
  mockConfig.artificialDelayMs = 80;
  if (options?.seedFirstSession) {
    createMockSession(true);
  }
}

export function createMockSession(seedInitialDocuments?: boolean): SessionResponse {
  hydrateMockState();
  const shouldSeed = seedInitialDocuments ?? sessionCounter === 0;
  sessionCounter += 1;
  const suffix = sessionCounter.toString(16).padStart(8, "0");
  const workspaceId = `session-${suffix}a1b2c3d4e5f60718293a4b5c`;
  const token = `mock_token_${suffix}_abcdefghijklmnopqrstuvwxyz01234`;
  const corpusId = "study-sessions";
  const expiresAt = Math.floor(Date.now() / 1000) + 28800;

  const session: SessionResponse = {
    token,
    workspace_id: workspaceId,
    corpus_id: corpusId,
    expires_at: expiresAt,
  };

  sessions.set(token, {
    session,
    documents: shouldSeed ? INITIAL_MOCK_DOCUMENTS.map((doc) => ({ ...doc })) : [],
    concepts: shouldSeed ? createSeedConcepts(workspaceId, corpusId) : [],
    expired: false,
    deleted: false,
  });

  persistMockState();
  return session;
}

export function getMockSessionStore(authHeader: string | null): MockSessionStore | null {
  hydrateMockState();
  if (!authHeader || !authHeader.startsWith("Bearer ")) return null;
  const token = authHeader.slice("Bearer ".length).trim();
  const entry = sessions.get(token);
  if (!entry || entry.deleted || entry.expired) return null;
  if (entry.session.expires_at <= Date.now() / 1000) {
    entry.expired = true;
    persistMockState();
    return null;
  }
  return entry;
}

export function saveMockMutation(): void {
  persistMockState();
}

export function expireMockSession(token: string): void {
  hydrateMockState();
  const entry = sessions.get(token);
  if (entry) {
    entry.expired = true;
    persistMockState();
  }
}

export function deleteMockSession(token: string): boolean {
  hydrateMockState();
  const entry = sessions.get(token);
  if (!entry) return false;
  entry.deleted = true;
  entry.documents = [];
  entry.concepts = [];
  persistMockState();
  return true;
}

export function inferConceptsForFilename(
  filename: string,
  documentId: string,
  workspaceId: string,
  corpusId: string,
): ConceptRecord[] {
  const lower = filename.toLowerCase();
  const results: ConceptRecord[] = [];
  const make = (
    canonicalId: string,
    name: string,
    aliases: string[],
    category: string,
    snippet: string,
    status: ConceptRecord["evidence_status"] = "supported",
  ): ConceptRecord => ({
    canonical_id: canonicalId,
    name,
    aliases,
    category,
    workspace_id: workspaceId,
    corpus_id: corpusId,
    document_id: documentId,
    filename,
    sources: [
      {
        chunk_id: `${documentId}_c1`,
        filename,
        page: 1,
        section: name,
        snippet,
      },
    ],
    evidence_status: status,
    extraction_method: "rule",
    fingerprint: `fp-${documentId.slice(0, 8)}`,
  });

  if (lower.includes("sort") || lower.includes("sap_xep")) {
    results.push(
      make(
        "quick_sort",
        "Quick Sort",
        ["quicksort", "sắp xếp nhanh"],
        "Sorting & Searching",
        "Quick Sort chọn phần tử chốt (pivot) để phân hoạch mảng, độ phức tạp trung bình O(n log n).",
      ),
      make(
        "merge_sort",
        "Merge Sort",
        ["mergesort", "sắp xếp trộn"],
        "Sorting & Searching",
        "Merge Sort chia đôi mảng đệ quy và trộn tuyến tính, đạt O(n log n) ở mọi trường hợp.",
      ),
    );
  }
  if (lower.includes("hash") || lower.includes("bam")) {
    results.push(
      make(
        "hash_table",
        "Hash Table",
        ["hashing", "bảng băm"],
        "Hashing",
        "Bảng băm ánh xạ khóa vào chỉ mục qua hàm băm và xử lý đụng độ bằng Chaining hoặc Open Addressing.",
      ),
    );
  }
  if (lower.includes("stack") || lower.includes("queue")) {
    results.push(
      make(
        "stack",
        "Stack",
        ["ngăn xếp", "lifo"],
        "Linear Structures",
        "Stack hoạt động theo nguyên tắc LIFO với thao tác push và pop trong O(1).",
      ),
    );
  }
  if (results.length === 0) {
    results.push(
      make(
        "binary_search",
        "Binary Search",
        ["tìm kiếm nhị phân"],
        "Sorting & Searching",
        `Nội dung trích xuất từ ${filename}: thuật toán tìm kiếm nhị phân chia đôi không gian tìm kiếm O(log n).`,
      ),
    );
  }
  return results;
}
