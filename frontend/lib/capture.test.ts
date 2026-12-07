import { describe, expect, it } from "vitest";
import { nextView, pickMimeType } from "./capture";

describe("pickMimeType", () => {
  it("prefers mp4, then webm", () => {
    expect(pickMimeType(() => true)).toBe("video/mp4");
    expect(pickMimeType((t) => t.startsWith("video/webm"))).toBe("video/webm;codecs=vp9");
    expect(pickMimeType((t) => t === "video/webm")).toBe("video/webm");
  });
  it("returns null when the browser cannot record (use the file picker)", () => {
    expect(pickMimeType(() => false)).toBeNull();
  });
});

describe("nextView", () => {
  it("returns the first view not yet done, then null", () => {
    expect(nextView(["bed", "desk", "bath"], ["bed"])).toBe("desk");
    expect(nextView(["bed", "desk"], ["desk", "bed"])).toBeNull();
    expect(nextView([], [])).toBeNull();
  });
});
