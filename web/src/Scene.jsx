import { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Environment, Lightformer, PerformanceMonitor } from '@react-three/drei';
import { ConvexGeometry } from 'three/examples/jsm/geometries/ConvexGeometry.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
function rng(seed) { return () => { seed |= 0; seed = seed + 0x6d2b79f5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

// Split a faceted boulder into the pieces it would really break into (a Voronoi fracture).
function fracture(pieces, seed) {
  const r = rng(seed), dir = () => { const z = r() * 2 - 1, a = r() * 6.2832, s = Math.sqrt(1 - z * z); return V(s * Math.cos(a), z, s * Math.sin(a)); };
  const skin = Array.from({ length: 20 }, (_, i) => { const y = 1 - 2 * (i + 0.5) / 20, a = i * 2.39996, s = Math.sqrt(1 - y * y); return { n: V(s * Math.cos(a), y, s * Math.sin(a)).addScaledVector(dir(), 0.28).normalize(), d: 1.22 + r() * 0.26 }; });
  const seeds = Array.from({ length: pieces }, () => dir().multiplyScalar(0.35 + r() * 0.75));
  return seeds.map((p, i) => {
    const planes = [...skin, ...seeds.filter((_, j) => j !== i).map(q => { const n = q.clone().sub(p), m = q.clone().add(p).multiplyScalar(0.5); n.normalize(); return { n, d: n.dot(m) - 0.012 }; })];
    const pts = [];
    for (let a = 0; a < planes.length; a++) for (let b = a + 1; b < planes.length; b++) for (let c = b + 1; c < planes.length; c++) {
      const [A, B, C] = [planes[a], planes[b], planes[c]], bc = B.n.clone().cross(C.n), det = A.n.dot(bc);
      if (Math.abs(det) < 1e-5) continue;
      const v = bc.multiplyScalar(A.d).add(C.n.clone().cross(A.n).multiplyScalar(B.d)).add(A.n.clone().cross(B.n).multiplyScalar(C.d)).divideScalar(det);
      if (planes.every(q => q.n.dot(v) <= q.d + 1e-5)) pts.push(v);
    }
    if (pts.length < 4) return null;
    const mid = pts.reduce((s, v) => s.add(v), V(0, 0, 0)).divideScalar(pts.length);
    const geo = new ConvexGeometry(pts.map(v => v.clone().sub(mid)));
    const edges = new THREE.EdgesGeometry(geo, 12), P = geo.attributes.position, N = geo.attributes.normal, n = V(0, 0, 0), q = V(0, 0, 0);
    // Pillow each facet a little: light then travels across it instead of switching on and off.
    for (let j = 0; j < P.count; j++) { q.fromBufferAttribute(P, j).normalize(); n.fromBufferAttribute(N, j).lerp(q, 0.42).normalize(); N.setXYZ(j, n.x, n.y, n.z); }
    return { geo, edges, mid, out: mid.clone().normalize(), spin: dir(), k: 0.6 + r() * 0.8 };
  }).filter(Boolean);
}

const ease = t => t * t * (3 - 2 * t), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));

function Rock({ still, busy, dash }) {
  const root = useRef(), core = useRef(), parts = useRef([]), pieces = useMemo(() => fracture(11, 41), []);
  const { size, viewport } = useThree(), s = useRef({ open: 0.7, x: 0, y: 0, mx: 0, my: 0, heat: 0, age: 0 });
  const rows = useMemo(() => { const r = rng(5); return Array.from({ length: 7 }, (_, y) => [0.34, 0.2, 0.26].map((w, x) => ({ x: [-0.31, 0.03, 0.33][x], y: 0.42 - y * 0.14, w: w * (0.6 + r() * 0.4) }))).flat(); }, []);
  useEffect(() => { const f = e => { s.current.mx = e.clientX / innerWidth * 2 - 1; s.current.my = e.clientY / innerHeight * 2 - 1; }; addEventListener('pointermove', f, { passive: true }); return () => removeEventListener('pointermove', f); }, []);
  useFrame(({ clock }, dt) => {
    const d = Math.min(dt, 0.3), t = still ? 2 : clock.elapsedTime, wide = size.width > 900, k = 1 - Math.exp(-d * (still ? 60 : 4)), c = s.current;
    const max = Math.max(1, document.documentElement.scrollHeight - innerHeight), page = dash ? 2 : scrollY / innerHeight, end = dash ? 0 : clamp((scrollY - max + innerHeight * 1.1) / (innerHeight * 0.9));
    const intro = still ? 0 : 1 - ease(clamp((c.age += d) / 0.9)), away = ease(clamp(page / 1.1));
    // Whole at the top, drawn apart while you read, whole again at the end.
    const open = intro * 0.7 + away * (1 - ease(end)) * (wide ? 0.95 : 1.9) + (busy.current ? 0.16 + Math.sin(t * 5) * 0.05 : 0) + (still ? 0 : Math.sin(t * 0.7) * 0.012);
    c.open += (open - c.open) * k;
    const px = wide ? viewport.width * (0.262 + 0.2 * away * (1 - end) - 0.04 * end) : 0, py = wide ? 0.1 - away * 0.2 * (1 - end) : viewport.height * (0.27 - 0.05 * away);
    c.x += (px - c.x) * k; c.y += (py - c.y) * k; c.heat += ((busy.current ? 1 : 0) - c.heat) * k;
    const g = root.current; g.position.set(c.x, c.y, 0); g.scale.setScalar(wide ? 0.98 : Math.min(0.72, viewport.width * 0.25));
    g.rotation.y += ((t * 0.13 + scrollY * 0.0011 + c.mx * 0.32) - g.rotation.y) * k; g.rotation.x += ((0.18 + c.my * 0.2) - g.rotation.x) * k; g.rotation.z = -0.16;
    pieces.forEach((p, i) => { const m = parts.current[i]; if (!m) return; const o = c.open * p.k; m.position.copy(p.mid).addScaledVector(p.out, o * 1.5); m.rotation.set(p.spin.x * o * 1.4, p.spin.y * o * 1.4, p.spin.z * o * 1.4); });
    // The data is only lit while the rock is whole, so it never sits behind text you are reading.
    const lit = 1 - away * (1 - ease(end)); core.current.rotation.y = -g.rotation.y * 0.85; core.current.scale.setScalar(Math.max(0.001, lit * (1 - intro * 0.6))); core.current.visible = lit > 0.02;
    edge.opacity = 0.2 + 0.42 * lit; glass.envMapIntensity += ((dash ? 0.1 : 0.35 + 1.55 * lit) - glass.envMapIntensity) * k;
    core.current.children.forEach((b, i) => { b.material.emissiveIntensity = 1.25 + c.heat * (1.2 + 1.6 * Math.max(0, Math.sin(t * 7 - i * 0.5))); });
  });
  const glass = useMemo(() => new THREE.MeshPhysicalMaterial({ color: '#ffffff', transmission: 1, thickness: 1.1, ior: 1.42, roughness: 0, dispersion: 6, iridescence: 0.6, iridescenceIOR: 1.3, iridescenceThicknessRange: [180, 520], specularIntensity: 1, envMapIntensity: 1.9, attenuationColor: new THREE.Color('#bcd2f2'), attenuationDistance: 5, side: THREE.FrontSide }), []);
  const edge = useMemo(() => new THREE.LineBasicMaterial({ color: '#fff6e6', transparent: true, opacity: 0.6, blending: THREE.AdditiveBlending, depthWrite: false }), []);
  const bar = useMemo(() => new THREE.BoxGeometry(1, 0.052, 0.03), []);
  return (
    <group ref={root}>
      {pieces.map((p, i) => <mesh key={i} ref={m => { parts.current[i] = m; }} geometry={p.geo} material={glass}><lineSegments geometry={p.edges} material={edge} /></mesh>)}
      <group ref={core}>{rows.map((q, i) => <mesh key={i} geometry={bar} position={[q.x, q.y, 0]} scale={[q.w, 1, 1]}><meshStandardMaterial color="#000" emissive={i < 3 ? '#fffdf6' : '#d6e6ff'} emissiveIntensity={1.25} toneMapped={false} /></mesh>)}</group>
    </group>
  );
}

// The only colour on the page: a soft spectral ring that the glass bends.
const HALO = {
  uniforms: { t: { value: 0 }, a: { value: 1 }, c: { value: new THREE.Vector2(0.75, 0.5) }, p: { value: 0 } },
  vertexShader: 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.9999,1.);}',
  fragmentShader: `varying vec2 u;uniform float t,a,p;uniform vec2 c;
    float h(vec2 q){return fract(sin(dot(q,vec2(127.1,311.7)))*43758.5453);}
    float n(vec2 q){vec2 i=floor(q),f=fract(q);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+1.),f.x),f.y);}
    vec3 spec(float x){return clamp(vec3(1.5-abs(4.*x-3.),1.5-abs(4.*x-2.),1.5-abs(4.*x-1.)),0.,1.);}
    void main(){vec2 q=(u-c)*vec2(a,1.);float r=length(q),g=atan(q.y,q.x);
      float w=n(vec2(g*1.2+t*.05,t*.07))*.5+n(q*2.4+t*.04)*.5;
      float R=.52+.07*w+.1*p, band=(r-R)/.17;
      float ring=exp(-band*band)*(.28+.72*w)*(.55+.45*sin(g*2.+t*.1+1.));
      vec3 col=vec3(.050,.054,.062)+mix(vec3(.16,.26,.55),spec(clamp(.5-band*.42,0.,1.)),.42)*ring*(.92-.62*p);
      col+=vec3(.02,.035,.07)*exp(-r*r*2.2);
      vec2 s=q-vec2(-.05,.13);col+=mix(vec3(.30,.44,.66),vec3(.72,.70,.66),exp(-dot(s,s)*26.))*exp(-dot(s,s)*(9.+3.*w))*(.62*(1.-p));
      col+=(h(u*vec2(1931.,1097.)+t)-.5)*.014;gl_FragColor=vec4(pow(max(col,0.),vec3(2.2)),1.);
      #include <colorspace_fragment>
    }`,
};
function Halo({ still, dash }) {
  const m = useRef(), { size } = useThree();
  useFrame(({ clock }) => { const w = size.width > 900, u = m.current.uniforms, p = dash ? 1 : clamp(scrollY / innerHeight); u.t.value = still ? 3 : clock.elapsedTime; u.a.value = size.width / size.height; u.p.value += (p - u.p.value) * 0.08; u.c.value.set(w ? 0.755 - p * 0.2 : 0.5, w ? 0.52 : 0.76); });
  return <mesh frustumCulled={false} renderOrder={-10}><planeGeometry args={[2, 2]} /><shaderMaterial ref={m} args={[HALO]} depthWrite={false} depthTest={false} /></mesh>;
}

export default function Scene({ busy, dash }) {
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const [dpr, setDpr] = useState(Math.min(1.6, devicePixelRatio || 1));
  return (
    <Canvas className="scene" aria-hidden="true" dpr={dpr} camera={{ position: [0, 0, 6.2], fov: 34 }} gl={{ antialias: true, powerPreference: 'high-performance' }} onCreated={({ gl }) => { gl.transmissionResolutionScale = 0.8; }}>
      <PerformanceMonitor onDecline={() => setDpr(d => Math.max(0.7, d * 0.8))} flipflops={2} />
      <Halo still={still} dash={dash} />
      <Rock still={still} busy={busy} dash={dash} />
      <Environment resolution={512} frames={1}>
        <color attach="background" args={['#050608']} />
        <Lightformer form="rect" intensity={5} position={[-3, 3, 3]} scale={[4, 1.1, 1]} color="#fff8ec" />
        <Lightformer form="rect" intensity={3.2} position={[4, 0.6, 2]} scale={[0.5, 5, 1]} color="#dcebff" />
        <Lightformer form="rect" intensity={2.4} position={[-4.5, -1, 0]} scale={[0.35, 5, 1]} color="#a8c4ff" />
        <Lightformer form="rect" intensity={7} position={[0.5, 4, -2]} scale={[5, 0.35, 1]} color="#ffffff" />
        <Lightformer form="rect" intensity={4} position={[2.5, -2, 4]} scale={[0.25, 3, 1]} color="#fff1d8" />
        <Lightformer form="ring" intensity={2} position={[1, -3.5, 2]} scale={1.6} color="#ffe2bd" />
      </Environment>
    </Canvas>
  );
}
