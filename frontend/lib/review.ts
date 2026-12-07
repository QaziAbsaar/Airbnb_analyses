import type { Box, Comparison } from "./types";

type Rect = { x: number; y: number; w: number; h: number };
type PctBox = { left: number; top: number; width: number; height: number };

/** Region of the image to show around a finding (box padded, clipped to the image) and the box inside it, in %. */
export function cropStyle(box: Box | null, imgW: number, imgH: number, pad = 40): { crop: Rect; box: PctBox | null } {
  const whole = { crop: { x: 0, y: 0, w: imgW, h: imgH }, box: null };
  if (!box) return whole;
  const bx1 = Math.max(0, box.x1), by1 = Math.max(0, box.y1);
  const bx2 = Math.min(imgW, box.x2), by2 = Math.min(imgH, box.y2);
  if (bx2 <= bx1 || by2 <= by1) return whole;
  const x = Math.max(0, bx1 - pad), y = Math.max(0, by1 - pad);
  const w = Math.min(imgW, bx2 + pad) - x, h = Math.min(imgH, by2 + pad) - y;
  return {
    crop: { x, y, w, h },
    box: { left: ((bx1 - x) / w) * 100, top: ((by1 - y) / h) * 100, width: ((bx2 - bx1) / w) * 100, height: ((by2 - by1) / h) * 100 },
  };
}

export function reportState(c: Comparison): { enabled: boolean; reason: string } {
  if (c.status === "failed") return { enabled: false, reason: "The comparison failed. Try it again first." };
  if (c.status !== "done") return { enabled: false, reason: "The comparison is still running." };
  const n = c.counts.pending;
  if (n) return { enabled: false, reason: `Review ${n} more ${n === 1 ? "finding" : "findings"} first.` };
  if (c.reported_at) return { enabled: true, reason: "Report issued. Decisions are locked." };
  return { enabled: true, reason: "Downloading the report locks every decision." };
}
