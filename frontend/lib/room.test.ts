import { describe, expect, it } from "vitest";
import { isValidViewId, pickPair, toViewId } from "./room";
import type { Inspection } from "./types";

const insp = (id: number, stage: Inspection["stage"], status: Inspection["status"] = "done"): Inspection => ({
  id, room_id: 1, stage, status, error: null, missing_views: [], created_at: "2026-12-08T10:00:00", keyframes: [],
});

describe("view names", () => {
  it("matches the backend rule", () => {
    expect(isValidViewId("bed_left-2")).toBe(true);
    expect(isValidViewId("Bed")).toBe(false);
    expect(isValidViewId("../etc")).toBe(false);
    expect(isValidViewId("")).toBe(false);
    expect(isValidViewId("a".repeat(41))).toBe(false);
  });
  it("turns a typed name into a view id", () => {
    expect(toViewId("Bath Room 2")).toBe("bath-room-2");
    expect(toViewId("  Desk / window ")).toBe("desk-window");
    expect(toViewId("Ünïcode bed")).toBe("unicode-bed");
  });
});

describe("pickPair", () => {
  it("needs a finished before video", () => {
    expect(pickPair([insp(1, "after"), insp(2, "before", "processing")])).toEqual({ reason: "Record a before video first." });
  });
  it("needs an after video newer than the before video", () => {
    expect(pickPair([insp(1, "after"), insp(2, "before")])).toEqual({ reason: "Record the after video for this stay." });
  });
  it("picks the newest ready pair, accepting partial captures", () => {
    const list = [insp(1, "before"), insp(2, "before", "needs_recapture"), insp(3, "after", "failed"), insp(4, "after", "needs_recapture")];
    expect(pickPair(list)).toEqual({ before: 2, after: 4 });
  });
});
