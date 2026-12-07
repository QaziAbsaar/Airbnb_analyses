import { Suspense } from "react";
import { Loading } from "@/components/ui";
import { ReviewScreen } from "./ReviewScreen";

export default function ComparisonPage() {
  return (
    <Suspense fallback={<Loading what="Loading findings" />}>
      <ReviewScreen />
    </Suspense>
  );
}
