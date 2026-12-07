"use client";

import { usePathname, useRouter } from "next/navigation";
import { api } from "@/lib/api";

export function LogoutButton() {
  const path = usePathname();
  const router = useRouter();
  if (path === "/login") return null;
  return (
    <button
      className="text-sm text-white/80 underline-offset-4 hover:text-white hover:underline"
      onClick={async () => {
        await api("/auth/logout", { method: "POST" }).catch(() => undefined);
        router.push("/login");
      }}
    >
      Sign out
    </button>
  );
}
