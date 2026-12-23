import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Line } from "@react-three/drei";
import * as THREE from "three";

export interface Graph3DNode {
  id: string;
  label: string;
  kind?: string;
  citations?: number;
}
export interface Graph3DEdge {
  id: string | number;
  source: string;
  target: string;
  quote?: string;
  page?: number | null;
  paper_id?: number | null;
  relation?: string;
}

const PALETTE = {
  ivory: "#F5F2EA",
  ink: "#243B32",
  forest: "#477A60",
  sage: "#D6E2D6",
  mint: "#78B88C",
};

function GraphScene({
  nodes,
  edges,
  dark,
  reduceMotion,
  onSelectEdge,
  onSelectNode,
}: {
  nodes: Graph3DNode[];
  edges: Graph3DEdge[];
  dark: boolean;
  reduceMotion: boolean;
  onSelectEdge?: (e: Graph3DEdge) => void;
  onSelectNode?: (n: Graph3DNode) => void;
}) {
  const groupRef = useRef<THREE.Group>(null);
  const posMap = useMemo(() => {
    const m = new Map<string, [number, number, number]>();
    const count = Math.max(nodes.length, 1);
    nodes.forEach((n, i) => {
      const phi = Math.acos(1 - (2 * (i + 0.5)) / count);
      const theta = Math.PI * (1 + Math.sqrt(5)) * i;
      const r = n.kind === "concept" ? 2.1 : 1.35;
      m.set(n.id, [
        r * Math.sin(phi) * Math.cos(theta),
        r * Math.cos(phi) * 0.72,
        r * Math.sin(phi) * Math.sin(theta),
      ]);
    });
    return m;
  }, [nodes]);

  useFrame((_, delta) => {
    if (reduceMotion || document.hidden || !groupRef.current) return;
    groupRef.current.rotation.y += delta * 0.14;
  });

  const primary = dark ? PALETTE.mint : PALETTE.forest;
  const secondary = dark ? PALETTE.ivory : PALETTE.ink;

  return (
    <group ref={groupRef}>
      {edges.slice(0, 80).map((e) => {
        const a = posMap.get(e.source);
        const b = posMap.get(e.target);
        if (!a || !b) return null;
        return (
          <Line
            key={e.id}
            points={[a, b]}
            color={primary}
            lineWidth={1.3}
            transparent
            opacity={0.55}
            onClick={() => onSelectEdge?.(e)}
          />
        );
      })}
      {nodes.slice(0, 60).map((n) => {
        const p = posMap.get(n.id);
        if (!p) return null;
        const radius = n.kind === "concept" ? 0.12 : 0.18 + Math.min(0.14, (n.citations ?? 0) * 0.03);
        return (
          <mesh key={n.id} position={p} onClick={() => onSelectNode?.(n)}>
            <sphereGeometry args={[radius, 20, 20]} />
            <meshStandardMaterial
              color={n.kind === "concept" ? secondary : primary}
              emissive={primary}
              emissiveIntensity={n.kind === "concept" ? 0.08 : 0.3}
              roughness={0.35}
            />
          </mesh>
        );
      })}
    </group>
  );
}

export default function Graph3D({
  nodes,
  edges,
  dark = false,
  reduceMotion = false,
  onSelectEdge,
  onSelectNode,
  height = 300,
}: {
  nodes: Graph3DNode[];
  edges: Graph3DEdge[];
  dark?: boolean;
  reduceMotion?: boolean;
  onSelectEdge?: (e: Graph3DEdge) => void;
  onSelectNode?: (n: Graph3DNode) => void;
  height?: number;
}) {
  const [hidden, setHidden] = useState(false);

  useEffect(() => {
    const onVis = () => setHidden(document.hidden);
    document.addEventListener("visibilitychange", onVis);
    return () => document.removeEventListener("visibilitychange", onVis);
  }, []);

  if (hidden) return <div style={{ height }} aria-hidden="true" />;

  return (
    <div role="region" aria-label="Interactive 3D literature map" style={{ width: "100%", height }}>
      <Canvas
        camera={{ position: [0, 0.2, 5.2], fov: 44 }}
        frameloop={reduceMotion ? "demand" : "always"}
        dpr={[1, 1.5]}
        gl={{ alpha: true, antialias: true, powerPreference: "low-power" }}
      >
        <ambientLight intensity={0.85} color={PALETTE.ivory} />
        <directionalLight position={[4, 4, 5]} intensity={1.1} color={PALETTE.ivory} />
        <GraphScene
          nodes={nodes}
          edges={edges}
          dark={dark}
          reduceMotion={reduceMotion}
          onSelectEdge={onSelectEdge}
          onSelectNode={onSelectNode}
        />
      </Canvas>
    </div>
  );
}
