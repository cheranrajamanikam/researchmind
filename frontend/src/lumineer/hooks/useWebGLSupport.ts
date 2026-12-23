import { useEffect, useState } from "react";

declare global {
  interface Window {
    __LM_DISABLE_WEBGL__?: boolean;
  }
}

export function detectWebGL(): boolean {
  if (typeof window === "undefined") return false;
  if (window.__LM_DISABLE_WEBGL__) return false;
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2") || canvas.getContext("webgl"));
  } catch {
    return false;
  }
}

export function useWebGLSupport(): boolean {
  const [ok, setOk] = useState(false);
  useEffect(() => {
    setOk(detectWebGL());
  }, []);
  return ok;
}
