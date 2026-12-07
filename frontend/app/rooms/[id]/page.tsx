import { Suspense } from "react";
import { Loading } from "@/components/ui";
import { RoomScreen } from "./RoomScreen";

export default function RoomPage() {
  return (
    <Suspense fallback={<Loading what="Loading room" />}>
      <RoomScreen />
    </Suspense>
  );
}
