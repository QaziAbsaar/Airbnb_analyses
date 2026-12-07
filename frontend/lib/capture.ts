const TYPES = ["video/mp4", "video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"];

/** Best container MediaRecorder supports here; null means no in-browser recording (fall back to the file picker). */
export function pickMimeType(isSupported: (type: string) => boolean): string | null {
  return TYPES.find((t) => isSupported(t)) ?? null;
}

export function nextView(views: string[], done: string[]): string | null {
  return views.find((v) => !done.includes(v)) ?? null;
}
