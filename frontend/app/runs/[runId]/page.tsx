import { RunDetailRoute } from "@/components/run-detail-route";

type RunDetailPageProps = {
  params: {
    runId: string;
  };
};

export default function RunDetailPage({ params }: RunDetailPageProps) {
  return <RunDetailRoute runId={params.runId} />;
}
