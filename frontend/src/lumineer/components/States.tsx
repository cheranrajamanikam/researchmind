import { AlertCircle, BookOpen, Loader2, WifiOff } from "lucide-react";
import type { ReactNode } from "react";

export function LmLoading({ label = "Loading…" }: { label?: string }) {
  return (
    <div role="status" style={{ display: "flex", alignItems: "center", gap: 10, padding: 18, color: "var(--lm-ink-72)", fontSize: 16 }}>
      <Loader2 size={18} aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

export function LmEmpty({ title, text, action }: { title: string; text: string; action?: ReactNode }) {
  return (
    <div style={{ padding: 20, textAlign: "center", display: "grid", gap: 10, justifyItems: "center" }}>
      <BookOpen size={24} color="var(--lm-primary)" aria-hidden="true" />
      <b style={{ fontSize: 18 }}>{title}</b>
      <p style={{ margin: 0, maxWidth: 420, fontSize: 15, color: "var(--lm-ink-72)" }}>{text}</p>
      {action}
    </div>
  );
}

export function LmError({ message, offline = false, onRetry }: { message: string; offline?: boolean; onRetry?: () => void }) {
  return (
    <div role="alert" style={{ padding: 18, display: "grid", gap: 8 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        {offline ? <WifiOff size={18} aria-hidden="true" /> : <AlertCircle size={18} aria-hidden="true" />}
        <b style={{ fontSize: 16 }}>{offline ? "Offline" : "Could not load data"}</b>
      </div>
      <p style={{ margin: 0, fontSize: 15, color: "var(--lm-ink-72)" }}>{message}</p>
      {onRetry && (
        <div>
          <button type="button" className="lm-btn" onClick={onRetry}>Try again</button>
        </div>
      )}
    </div>
  );
}
