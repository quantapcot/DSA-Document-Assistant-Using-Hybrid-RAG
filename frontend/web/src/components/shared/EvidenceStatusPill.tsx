import { CheckCircle2, HelpCircle, Info } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import type { EvidenceStatus } from "@/types/api";

export function EvidenceStatusPill({ status }: { status: EvidenceStatus }) {
  if (status === "supported") {
    return (
      <Badge variant="success" className="shrink-0 whitespace-nowrap" title="Khái niệm có giải thích thực chất trong tài liệu, phù hợp để tạo Quiz">
        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>Đầy đủ bằng chứng</span>
      </Badge>
    );
  }
  if (status === "mentioned_only") {
    return (
      <Badge variant="warning" className="shrink-0 whitespace-nowrap" title="Khái niệm chỉ được nhắc tên lướt qua hoặc nằm trong mục lục, chưa được giảng giải sâu">
        <Info className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>Chỉ nhắc qua</span>
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className="shrink-0 whitespace-nowrap" title="Mức độ hỗ trợ trong tài liệu chưa rõ ràng">
      <HelpCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>Chưa chắc chắn</span>
    </Badge>
  );
}
