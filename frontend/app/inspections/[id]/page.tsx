import { Suspense } from "react";
import { Loading } from "@/components/ui";
import { InspectionScreen } from "./InspectionScreen";

export default function InspectionPage() {
  return (
    <Suspense fallback={<Loading what="Loading video" />}>
      <InspectionScreen />
    </Suspense>
  );
}
