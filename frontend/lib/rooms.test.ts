import { describe, expect, it } from "vitest";
import { roomStatus } from "./rooms";
import type { Inspection } from "./types";

const insp = (id: number, stage: Inspection["stage"], status: Inspection["status"]): Inspection => ({
  id, room_id: 1, stage, status, error: null, missing_views: [], created_at: "2026-12-08T10:00:00", keyframes: [],
});

describe("roomStatus", () => {
  it("says the room has not been inspected", () => {
    expect(roomStatus([])).toEqual({ label: "Not inspected yet", tone: "muted" });
  });
  it("uses the newest inspection, whatever the list order", () => {
    expect(roomStatus([insp(9, "after", "needs_recapture"), insp(3, "before", "done")]))
      .toEqual({ label: "Re-record after video", tone: "medium" });
    expect(roomStatus([insp(3, "before", "done"), insp(9, "after", "done")]))
      .toEqual({ label: "Ready to compare", tone: "ok" });
  });
  it("reports processing and failure", () => {
    expect(roomStatus([insp(1, "before", "processing")])).toEqual({ label: "Processing before video", tone: "muted" });
    expect(roomStatus([insp(1, "before", "failed")])).toEqual({ label: "Before video failed", tone: "high" });
  });
  it("a finished before video means the room is checked in", () => {
    expect(roomStatus([insp(1, "before", "done")])).toEqual({ label: "Checked in", tone: "ok" });
  });
});
