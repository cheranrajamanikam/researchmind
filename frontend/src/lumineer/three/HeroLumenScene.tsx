import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import * as THREE from "three";

const PALETTE = {
  ivory: "#F5F2EA",
  ink: "#243B32",
  forest: "#477A60",
  sage: "#D6E2D6",
  mint: "#78B88C",
  pine: "#202E26",
};

function LumenGroup({ dark, reduceMotion }: { dark: boolean; reduceMotion: boolean }) {
  const groupRef = useRef<THREE.Group>(null);
  const particlesRef = useRef<THREE.Points>(null);

  const positions = useMemo(() => {
    const arr = new Float32Array(90 * 3);
    for (let i = 0; i < 90; i++) {
      const angle = (i * 2.39996) % (Math.PI * 2);
      const r = 1.6 + (i % 7) * 0.22;
      arr[i * 3] = Math.cos(angle) * r;
      arr[i * 3 + 1] = ((i % 11) - 5) * 0.24;
      arr[i * 3 + 2] = Math.sin(angle) * r;
    }
    return arr;
  }, []);

  useFrame((state, delta) => {
    if (reduceMotion || document.hidden) return;
    if (groupRef.current) {
      groupRef.current.rotation.y += delta * 0.16;
      const targetX = state.pointer.y * 0.12;
      const targetY = state.pointer.x * 0.16;
      groupRef.current.rotation.x = THREE.MathUtils.lerp(groupRef.current.rotation.x, targetX, 0.04);
      groupRef.current.position.x = THREE.MathUtils.lerp(groupRef.current.position.x, targetY, 0.04);
    }
    if (particlesRef.current) {
      particlesRef.current.rotation.y -= delta * 0.05;
    }
  });

  const sheetColor = dark ? PALETTE.pine : PALETTE.ivory;
  const sphereColor = dark ? PALETTE.mint : PALETTE.forest;

  return (
    <group ref={groupRef}>
      <mesh>
        <sphereGeometry args={[0.92, 48, 48]} />
        <meshPhysicalMaterial
          color={sphereColor}
          emissive={sphereColor}
          emissiveIntensity={dark ? 0.45 : 0.22}
          roughness={0.22}
          transmission={0.35}
          transparent
          opacity={0.78}
        />
      </mesh>
      <mesh rotation={[Math.PI / 2.2, 0.25, 0]}>
        <torusGeometry args={[1.45, 0.025, 16, 96]} />
        <meshStandardMaterial color={dark ? PALETTE.mint : PALETTE.ink} transparent opacity={0.55} />
      </mesh>
      {[0, 1, 2, 3].map((i) => (
        <mesh key={i} position={[Math.sin(i * 1.4) * 1.15, (i - 1.5) * 0.42, -0.5 + i * 0.18]} rotation={[0.15 * i, 0.35 * i, -0.08 * i]}>
          <boxGeometry args={[0.95, 1.25, 0.02]} />
          <meshStandardMaterial color={sheetColor} transparent opacity={0.62} roughness={0.65} />
        </mesh>
      ))}
      <points ref={particlesRef}>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[positions, 3]} />
        </bufferGeometry>
        <pointsMaterial size={0.045} color={sphereColor} transparent opacity={0.72} />
      </points>
    </group>
  );
}

export default function HeroLumenScene({ dark = false, reduceMotion = false }: { dark?: boolean; reduceMotion?: boolean }) {
  const [hidden, setHidden] = useState(false);

  useEffect(() => {
    const onVis = () => setHidden(document.hidden);
    document.addEventListener("visibilitychange", onVis);
    return () => document.removeEventListener("visibilitychange", onVis);
  }, []);

  if (hidden) return null;

  return (
    <div style={{ width: "100%", height: "100%", minHeight: 320 }} aria-hidden="true">
      <Canvas
        camera={{ position: [0, 0, 4.8], fov: 42 }}
        frameloop={reduceMotion ? "demand" : "always"}
        dpr={[1, 1.75]}
        gl={{ alpha: true, antialias: true, powerPreference: "low-power" }}
      >
        <ambientLight intensity={dark ? 0.65 : 0.9} color={PALETTE.ivory} />
        <directionalLight position={[4, 5, 4]} intensity={1.2} color={PALETTE.ivory} />
        <pointLight position={[-3, -2, 3]} intensity={0.8} color={dark ? PALETTE.mint : PALETTE.forest} />
        <LumenGroup dark={dark} reduceMotion={reduceMotion} />
      </Canvas>
    </div>
  );
}
