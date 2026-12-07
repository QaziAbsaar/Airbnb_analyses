import { Suspense } from "react";
import { Loading } from "@/components/ui";
import { CaptureScreen } from "./CaptureScreen";

export default function CapturePage() {
  return (
    <Suspense fallback={<Loading what="Opening camera" />}>
      <CaptureScreen />
    </Suspense>
  );
}
