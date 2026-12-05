import { Alert } from "@/components/ui/Alert";
import { Spinner } from "@/components/ui/Spinner";
import { EmptyState } from "@/components/ui/EmptyState";

export function QueryState({ query, emptyTitle = "Nothing here yet", emptyDescription, children }) {
  if (query.isLoading) {
    return (
      <div className="flex justify-center py-16">
        <Spinner className="h-8 w-8" />
      </div>
    );
  }
  if (query.isError) {
    return <Alert tone="error">{query.error?.message || "Failed to load data"}</Alert>;
  }
  const data = query.data;
  const list = Array.isArray(data) ? data : data?.results;
  if (list && list.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  }
  return children(data);
}
