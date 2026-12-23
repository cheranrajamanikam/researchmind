/** Refined scholarly line-art SVGs strictly using Lumineer palette tokens. No people or characters. */

export function LibraryShelfArt({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 1200 180" fill="none" className={className} aria-hidden="true" style={{ width: "100%", height: "auto", display: "block" }}>
      <path d="M0 160 H1200" stroke="var(--lm-border-strong)" strokeWidth="2" />
      <rect x="70" y="70" width="220" height="90" rx="8" fill="var(--lm-soft)" fillOpacity="0.45" stroke="var(--lm-ink)" strokeWidth="1.5" />
      <line x1="95" y1="88" x2="95" y2="150" stroke="var(--lm-ink)" strokeWidth="2" />
      <line x1="112" y1="80" x2="112" y2="150" stroke="var(--lm-primary)" strokeWidth="3" />
      <line x1="128" y1="92" x2="128" y2="150" stroke="var(--lm-ink)" strokeWidth="2" />
      <line x1="145" y1="84" x2="145" y2="150" stroke="var(--lm-ink)" strokeWidth="1.5" />
      <line x1="185" y1="95" x2="215" y2="150" stroke="var(--lm-primary)" strokeWidth="2" />
      <line x1="230" y1="84" x2="230" y2="150" stroke="var(--lm-ink)" strokeWidth="2" />
      <line x1="248" y1="88" x2="248" y2="150" stroke="var(--lm-primary)" strokeWidth="2" />

      {/* Reading lamp & beam */}
      <path d="M560 160 H640 M600 160 V90 L630 58" stroke="var(--lm-ink)" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M620 50 L652 72 L636 82 Z" fill="var(--lm-primary)" stroke="var(--lm-ink)" strokeWidth="1.5" />
      <polygon points="642,76 740,160 595,160" fill="var(--lm-primary)" fillOpacity="0.14" />

      {/* Open manuscript */}
      <path d="M480 148 Q520 132 560 148 Q600 132 640 148" stroke="var(--lm-ink)" strokeWidth="2" fill="var(--lm-surface)" />
      <path d="M890 120 L1020 120 L1040 160 L870 160 Z" fill="var(--lm-soft)" fillOpacity="0.4" stroke="var(--lm-ink)" strokeWidth="1.5" />
      <circle cx="960" cy="82" r="24" stroke="var(--lm-primary)" strokeWidth="1.8" strokeDasharray="4 4" />
      <circle cx="978" cy="68" r="5" fill="var(--lm-primary)" />
    </svg>
  );
}

export function JourneyIllustration({ index }: { index: number }) {
  const variant = index % 4;
  return (
    <svg viewBox="0 0 220 160" fill="none" aria-hidden="true" style={{ width: "100%", maxWidth: 220, height: "auto" }}>
      <circle cx="110" cy="80" r="62" fill="var(--lm-soft)" fillOpacity="0.55" />
      {variant === 0 && (
        <>
          <rect x="64" y="42" width="92" height="76" rx="10" fill="var(--lm-surface)" stroke="var(--lm-ink)" strokeWidth="2" />
          <line x1="80" y1="64" x2="140" y2="64" stroke="var(--lm-primary)" strokeWidth="2.4" strokeLinecap="round" />
          <line x1="80" y1="80" x2="128" y2="80" stroke="var(--lm-ink)" strokeWidth="1.8" strokeLinecap="round" />
          <line x1="80" y1="96" x2="118" y2="96" stroke="var(--lm-muted)" strokeWidth="1.8" strokeLinecap="round" />
        </>
      )}
      {variant === 1 && (
        <>
          <circle cx="98" cy="74" r="28" fill="var(--lm-surface)" stroke="var(--lm-ink)" strokeWidth="2.2" />
          <line x1="118" y1="94" x2="146" y2="122" stroke="var(--lm-primary)" strokeWidth="4" strokeLinecap="round" />
          <circle cx="98" cy="74" r="8" fill="var(--lm-primary)" fillOpacity="0.35" />
        </>
      )}
      {variant === 2 && (
        <>
          <line x1="70" y1="108" x2="110" y2="48" stroke="var(--lm-primary)" strokeWidth="2" />
          <line x1="110" y1="48" x2="152" y2="98" stroke="var(--lm-ink)" strokeWidth="2" />
          <line x1="70" y1="108" x2="152" y2="98" stroke="var(--lm-muted)" strokeWidth="1.8" strokeDasharray="4 4" />
          <circle cx="70" cy="108" r="9" fill="var(--lm-surface)" stroke="var(--lm-ink)" strokeWidth="2" />
          <circle cx="110" cy="48" r="11" fill="var(--lm-primary)" />
          <circle cx="152" cy="98" r="9" fill="var(--lm-surface)" stroke="var(--lm-ink)" strokeWidth="2" />
        </>
      )}
      {variant === 3 && (
        <>
          <path d="M56 108 Q84 90 110 108 Q136 90 164 108 V52 Q136 36 110 52 Q84 36 56 52 Z" fill="var(--lm-surface)" stroke="var(--lm-ink)" strokeWidth="2" />
          <line x1="110" y1="52" x2="110" y2="108" stroke="var(--lm-primary)" strokeWidth="1.8" />
          <circle cx="152" cy="42" r="5" fill="var(--lm-primary)" />
        </>
      )}
    </svg>
  );
}
