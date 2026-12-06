import { AlertCircle, CheckCircle2, CloudOff, Database, FlaskConical, RefreshCw } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { apiClient, USE_MOCK_API } from "@/api/client";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";

export function BackendStatusBadge() {
  const healthQuery = useQuery({
    queryKey: ["system", "health"],
    queryFn: ({ signal }) => apiClient.checkHealth(signal),
    refetchInterval: 30_000,
    retry: false,
  });

  const readyQuery = useQuery({
    queryKey: ["system", "ready"],
    queryFn: ({ signal }) => apiClient.checkReady(signal),
    enabled: healthQuery.isSuccess,
    refetchInterval: 30_000,
    retry: false,
  });

  const handleRefresh = () => {
    void healthQuery.refetch();
    void readyQuery.refetch();
  };

  let variant: "success" | "warning" | "danger" | "default" = "default";
  let label = "Đang kiểm tra Backend…";
  let Icon = Database;

  if (healthQuery.isError) {
    variant = "danger";
    label = "Backend mất kết nối";
    Icon = CloudOff;
  } else if (healthQuery.isSuccess && readyQuery.isError) {
    variant = "warning";
    label = "Server sống · Qdrant/Retrieval chưa sẵn sàng (503)";
    Icon = AlertCircle;
  } else if (healthQuery.isSuccess && readyQuery.isSuccess) {
    variant = "success";
    label = USE_MOCK_API ? "Mock API sẵn sàng" : "Backend & Qdrant sẵn sàng";
    Icon = CheckCircle2;
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      {USE_MOCK_API && (
        <Badge variant="info" title="Ứng dụng đang dùng dữ liệu giả lập (VITE_USE_MOCK_API=true)" className="whitespace-nowrap">
          <FlaskConical className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>Chế độ Mock API</span>
        </Badge>
      )}
      <div className="inline-flex items-center gap-1">
        <Badge variant={variant} data-testid="backend-status-badge" className="whitespace-nowrap">
          <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{label}</span>
        </Badge>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          onClick={handleRefresh}
          aria-label="Kiểm tra lại trạng thái Backend"
          title="Kiểm tra lại trạng thái Backend"
          className="h-7 w-7 shrink-0"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${healthQuery.isFetching || readyQuery.isFetching ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
        </Button>
      </div>
    </div>
  );
}
