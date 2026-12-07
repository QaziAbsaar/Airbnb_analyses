// Shapes returned by the FastAPI backend (backend/app/routers/*).
export type Box = { x1: number; y1: number; x2: number; y2: number };
export type Stage = "before" | "after";
export type JobStatus = "queued" | "processing" | "done" | "needs_recapture" | "failed";

export type Room = {
  id: number;
  name: string;
  inventory: string[];
  created_at: string;
  references: { view_id: string; url: string }[];
};

export type Inspection = {
  id: number;
  room_id: number;
  stage: Stage;
  status: JobStatus;
  error: string | null;
  missing_views: string[] | null;
  created_at: string;
  keyframes: { view_id: string; url: string; sharpness: number }[];
};

export type Comparison = {
  id: number;
  before_id: number;
  after_id: number;
  room_id: number;
  status: "queued" | "processing" | "done" | "failed";
  error: string | null;
  missing_views: string[];
  counts: { pending: number; confirmed: number; rejected: number };
  created_at: string;
  reported_at: string | null;
};

export type Finding = {
  id: number;
  view_id: string;
  type: "missing" | "moved" | "new_item" | "damage" | "unchanged" | "not_verifiable";
  label: string;
  confidence: number;
  severity: "low" | "medium" | "high" | null;
  damage_type: string | null;
  box_before: Box | null;
  box_after: Box | null;
  review_status: "pending" | "confirmed" | "rejected";
  reviewer_note: string | null;
  reviewed_at: string | null;
  before_url: string | null;
  after_url: string | null;
};
