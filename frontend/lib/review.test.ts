import { describe, expect, it } from "vitest";
import { cropStyle, reportState } from "./review";
import type { Comparison } from "./types";

describe("cropStyle", () => {
  it("pads the box and places it inside the crop in percent", () => {
    const s = cropStyle({ x1: 100, y1: 100, x2: 200, y2: 150 }, 1000, 800, 40);
    expect(s.crop).toEqual({ x: 60, y: 60, w: 180, h: 130 });
    expect(s.box).toEqual({ left: (40 / 180) * 100, top: (40 / 130) * 100, width: (100 / 180) * 100, height: (50 / 130) * 100 });
  });
  it("clips at the image edge", () => {
    const s = cropStyle({ x1: 0, y1: 780, x2: 30, y2: 820 }, 1000, 800, 40);
    expect(s.crop).toEqual({ x: 0, y: 740, w: 70, h: 60 });
    expect(s.box).toEqual({ left: 0, top: (40 / 60) * 100, width: (30 / 70) * 100, height: (20 / 60) * 100 });
  });
  it("shows the whole image when there is no box or it is outside the image", () => {
    const whole = { crop: { x: 0, y: 0, w: 1000, h: 800 }, box: null };
    expect(cropStyle(null, 1000, 800)).toEqual(whole);
    expect(cropStyle({ x1: 2000, y1: 10, x2: 2100, y2: 50 }, 1000, 800)).toEqual(whole);
  });
});

const comp = (over: Partial<Comparison>): Comparison => ({
  id: 1, before_id: 1, after_id: 2, room_id: 1, status: "done", error: null, missing_views: [],
  counts: { pending: 0, confirmed: 1, rejected: 0 }, created_at: "2026-12-08T10:00:00", reported_at: null, ...over,
});

describe("reportState", () => {
  it("blocks while findings are pending, and says how many", () => {
    expect(reportState(comp({ counts: { pending: 2, confirmed: 0, rejected: 0 } })))
      .toEqual({ enabled: false, reason: "Review 2 more findings first." });
    expect(reportState(comp({ counts: { pending: 1, confirmed: 0, rejected: 0 } })).reason).toBe("Review 1 more finding first.");
  });
  it("blocks while running or failed", () => {
    expect(reportState(comp({ status: "processing" }))).toEqual({ enabled: false, reason: "The comparison is still running." });
    expect(reportState(comp({ status: "failed" }))).toEqual({ enabled: false, reason: "The comparison failed. Try it again first." });
  });
  it("warns that downloading locks the decisions, and says when it is locked", () => {
    expect(reportState(comp({}))).toEqual({ enabled: true, reason: "Downloading the report locks every decision." });
    expect(reportState(comp({ reported_at: "2026-12-08T11:00:00" })))
      .toEqual({ enabled: true, reason: "Report issued. Decisions are locked." });
  });
});
