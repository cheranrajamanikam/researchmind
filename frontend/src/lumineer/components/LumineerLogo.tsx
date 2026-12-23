import { NAME } from "@/brand";

/** Original Lumineer mark: ring + off-center bright node + light ray (lumen). Strictly palette colours. */
export function LumineerLogo({ size = 34, showText = true }: { size?: number; showText?: boolean }) {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 10 }}>
      <svg
        width={size}
        height={size}
        viewBox="0 0 36 36"
        role="img"
        aria-label={`${NAME} logo`}
        style={{ flex: "none" }}
      >
        <rect x="2" y="2" width="32" height="32" rx="10" fill="var(--lm-ink)" />
        <circle cx="17" cy="19" r="8.5" fill="none" stroke="var(--lm-bg)" strokeWidth="2.1" />
        <circle cx="23" cy="13" r="3.4" fill="var(--lm-primary)" />
        <line x1="23" y1="13" x2="30" y2="6" stroke="var(--lm-primary)" strokeWidth="2.2" strokeLinecap="round" />
        <line x1="25.5" y1="15" x2="31" y2="12" stroke="var(--lm-soft)" strokeWidth="1.4" strokeLinecap="round" />
      </svg>
      {showText && (
        <span
          style={{
            fontFamily: "var(--font-display)",
            fontSize: 23,
            fontWeight: 600,
            fontOpticalSizing: "auto",
            letterSpacing: "-0.03em",
            color: "var(--lm-ink)",
            lineHeight: 1,
          }}
        >
          {NAME}
        </span>
      )}
    </span>
  );
}
