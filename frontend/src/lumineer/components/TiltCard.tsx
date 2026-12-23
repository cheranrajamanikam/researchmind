import { useRef, useState, type ReactNode } from "react";
import { useApp } from "@/context/AppContext";

/** Subtle CSS 3D pointer tilt (max 5 deg) + specular highlight. Disabled under reduced motion or touch. */
export function TiltCard({
  children,
  className = "",
  glow = false,
  maxDeg = 5,
}: {
  children: ReactNode;
  className?: string;
  glow?: boolean;
  maxDeg?: number;
}) {
  const { reduceMotion } = useApp();
  const ref = useRef<HTMLDivElement>(null);
  const [transform, setTransform] = useState("rotateX(0deg) rotateY(0deg)");
  const [spec, setSpec] = useState<{ x: number; y: number; active: boolean }>({ x: 50, y: 50, active: false });

  const onMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (reduceMotion || e.pointerType === "touch" || !ref.current) return;
    const rect = ref.current.getBoundingClientRect();
    const px = (e.clientX - rect.left) / Math.max(rect.width, 1);
    const py = (e.clientY - rect.top) / Math.max(rect.height, 1);
    const ry = (px - 0.5) * maxDeg * 2;
    const rx = (0.5 - py) * maxDeg * 2;
    setTransform(`rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg)`);
    setSpec({ x: px * 100, y: py * 100, active: true });
  };

  const onLeave = () => {
    setTransform("rotateX(0deg) rotateY(0deg)");
    setSpec((s) => ({ ...s, active: false }));
  };

  return (
    <div className="lm-tilt-wrap" onPointerMove={onMove} onPointerLeave={onLeave}>
      <div
        ref={ref}
        className={`lm-card lm-tilt-inner ${glow ? "lm-card--glow" : ""} ${className}`}
        style={reduceMotion ? undefined : { transform }}
      >
        {!reduceMotion && (
          <span
            aria-hidden="true"
            className="lm-specular"
            style={{
              opacity: spec.active ? 0.45 : 0,
              background: `radial-gradient(circle at ${spec.x}% ${spec.y}%, color-mix(in srgb, var(--lm-primary) 26%, transparent), transparent 62%)`,
            }}
          />
        )}
        <div style={{ position: "relative", zIndex: 1 }}>{children}</div>
      </div>
    </div>
  );
}
