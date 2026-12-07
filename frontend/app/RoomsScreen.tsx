"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ErrorNote, errText, Loading } from "@/components/ui";
import { api } from "@/lib/api";
import { roomStatus, TONE_CLASS } from "@/lib/rooms";
import type { Inspection, Room } from "@/lib/types";

type Row = Room & { inspections: Inspection[] };

export function RoomsScreen() {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const router = useRouter();

  async function load() {
    try {
      const rooms = await api<Room[]>("/rooms");
      // ponytail: one request per room; add a status field to GET /rooms if a property has hundreds of rooms
      setRows(await Promise.all(rooms.map(async (r) => ({ ...r, inspections: await api<Inspection[]>(`/rooms/${r.id}/inspections`) }))));
    } catch (e) {
      setError(errText(e));
    }
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- async fetch; state is set after the await
    load();
  }, []);

  async function addRoom(form: FormData) {
    setError(null);
    try {
      const room = await api<Room>("/rooms", { method: "POST", body: { name: String(form.get("name")).trim() } });
      router.push(`/rooms/${room.id}`);
    } catch (e) {
      setError(errText(e));
    }
  }

  return (
    <>
      <h1 className="text-2xl font-bold">Rooms</h1>
      <ErrorNote error={error} />
      {rows === null && !error && <Loading what="Loading rooms" />}
      {rows?.length === 0 && <p className="mt-4 text-muted">No rooms yet. Add the first room below, then take one photo of each viewpoint.</p>}
      <ul className="mt-4 grid gap-3 sm:grid-cols-2">
        {rows?.map((r) => {
          const s = roomStatus(r.inspections);
          return (
            <li key={r.id}>
              <Link href={`/rooms/${r.id}`} className="flex items-center justify-between gap-3 rounded-md border border-line bg-white p-3 hover:border-corridor">
                <span className="plaque text-xl">{r.name}</span>
                <span className="text-right text-sm">
                  <span className={`block font-semibold ${TONE_CLASS[s.tone]}`}>{s.label}</span>
                  <span className="text-muted">{r.references.length} {r.references.length === 1 ? "view" : "views"}</span>
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
      <form action={addRoom} className="mt-8 flex max-w-md gap-2">
        <label className="flex-1">
          <span className="sr-only">Room name or number</span>
          <input name="name" required maxLength={200} placeholder="Room name or number, e.g. 204" className="field" />
        </label>
        <button className="btn">Add room</button>
      </form>
    </>
  );
}
