import { useCallback, useEffect, useRef } from "react";

const IMAGE_TYPES = ["image/png", "image/jpeg", "image/webp"];

function namedFile(blob) {
  const ext = blob.type.split("/")[1] === "jpeg" ? "jpg" : blob.type.split("/")[1] || "png";
  const stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-");
  return new File([blob], `pasted-image-${stamp}.${ext}`, { type: blob.type || "image/png" });
}

/** Pull the first image out of a paste event's clipboard data (screenshots, copied images). */
export function imageFromPasteEvent(event) {
  const items = event.clipboardData?.items || [];
  for (const item of items) {
    if (item.kind === "file" && item.type.startsWith("image/")) {
      const blob = item.getAsFile();
      if (blob) return namedFile(blob);
    }
  }
  const files = event.clipboardData?.files || [];
  for (const f of files) {
    if (f.type.startsWith("image/")) return namedFile(f);
  }
  return null;
}

/** Read an image via the async Clipboard API (for a "Paste" button). Throws a friendly Error. */
export async function readClipboardImage() {
  if (!navigator.clipboard?.read) {
    throw new Error("Is browser me Paste button kaam nahi karta — Ctrl+V dabaiye.");
  }
  let items;
  try {
    items = await navigator.clipboard.read();
  } catch {
    throw new Error("Clipboard padhne ki permission nahi mili. Allow karein, ya Ctrl+V dabaiye.");
  }
  for (const item of items) {
    const type = item.types.find((t) => t.startsWith("image/"));
    if (type) {
      const blob = await item.getType(type);
      // Chrome hands back PNG for screenshots; keep any supported type, else label as PNG
      return namedFile(IMAGE_TYPES.includes(blob.type) ? blob : new Blob([blob], { type: "image/png" }));
    }
  }
  throw new Error("Clipboard me koi image nahi mili. Pehle image copy karein (ya screenshot lein).");
}

/**
 * Accept Ctrl+V / Cmd+V image paste anywhere on the page while `enabled`.
 * Text pastes into inputs are left alone; only image pastes are captured.
 */
export function useClipboardImage(onImage, enabled = true) {
  const cb = useRef(onImage);
  cb.current = onImage;

  useEffect(() => {
    if (!enabled) return undefined;
    const handler = (event) => {
      const file = imageFromPasteEvent(event);
      if (!file) return;
      event.preventDefault();
      cb.current?.(file);
    };
    window.addEventListener("paste", handler);
    return () => window.removeEventListener("paste", handler);
  }, [enabled]);

  return useCallback(async () => cb.current?.(await readClipboardImage()), []);
}
