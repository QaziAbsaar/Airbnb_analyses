import { Suspense } from "react";
import { Loading } from "@/components/ui";
import { RoomsScreen } from "./RoomsScreen";

export default function Home() {
  return (
    <Suspense fallback={<Loading what="Loading rooms" />}>
      <RoomsScreen />
    </Suspense>
  );
}
