import { useEffect, useId, useRef, useState } from 'react';

// Liquid glass: a displacement map shaped like the panel's own bevel bends whatever is
// behind it, red, green and blue by slightly different amounts. Chromium can use an SVG
// filter as a backdrop; other browsers get the blur-only version from CSS.
const REFRACTS = typeof navigator !== 'undefined' && /Chrome\//.test(navigator.userAgent) && !matchMedia('(prefers-reduced-transparency: reduce)').matches;

function lensMap(w, h, r, bezel) {
  const s = Math.min(1, 420 / Math.max(w, h)), W = Math.max(2, Math.round(w * s)), H = Math.max(2, Math.round(h * s));
  const c = document.createElement('canvas'); c.width = W; c.height = H;
  const g = c.getContext('2d'), img = g.createImageData(W, H), d = img.data;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const px = (x + 0.5) / s - w / 2, py = (y + 0.5) / s - h / 2;
    const qx = Math.abs(px) - (w / 2 - r), qy = Math.abs(py) - (h / 2 - r);
    const ox = Math.max(qx, 0), oy = Math.max(qy, 0), len = Math.hypot(ox, oy);
    const inside = r - len - Math.min(Math.max(qx, qy), 0);            // distance in from the edge
    let nx = 0, ny = 0;
    if (len > 0) { nx = ox / len * Math.sign(px); ny = oy / len * Math.sign(py); }
    else if (qx > qy) nx = Math.sign(px); else ny = Math.sign(py);
    const t = Math.min(1, Math.max(0, inside / bezel)), k = (1 - Math.sqrt(1 - (1 - t) ** 2));  // circular bevel
    const i = (y * W + x) * 4;
    d[i] = 128 - nx * k * 127; d[i + 1] = 128 - ny * k * 127; d[i + 2] = 128; d[i + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  return c.toDataURL();
}

export default function Glass({ as: Tag = 'div', className = '', radius = 28, bezel = 26, depth = 64, blur = 3, children, ...rest }) {
  const ref = useRef(null), id = 'lg' + useId().replace(/\W/g, ''), [lens, setLens] = useState(null);
  useEffect(() => {
    const el = ref.current; if (!el) return;
    const light = e => { const b = el.getBoundingClientRect(); el.style.setProperty('--mx', `${e.clientX - b.left}px`); el.style.setProperty('--my', `${e.clientY - b.top}px`); };
    el.addEventListener('pointermove', light);
    if (!REFRACTS) return () => el.removeEventListener('pointermove', light);
    let t; const ro = new ResizeObserver(() => { clearTimeout(t); t = setTimeout(() => {
      const w = el.offsetWidth, h = el.offsetHeight; if (!w || !h) return;
      const r = Math.min(radius, w / 2, h / 2); setLens({ w, h, url: lensMap(w, h, r, Math.min(bezel, h / 2)) });
    }, 60); });
    ro.observe(el);
    return () => { ro.disconnect(); clearTimeout(t); el.removeEventListener('pointermove', light); };
  }, [radius, bezel]);
  const filter = lens ? `url(#${id}) blur(${blur * 0.35}px) saturate(1.35)` : undefined;
  return (
    <Tag ref={ref} className={`glass ${className}`} style={{ '--r': `${radius}px` }} {...rest}>
      <span className="glass-lens" aria-hidden="true" style={filter ? { backdropFilter: filter } : undefined} />
      <span className="glass-rim" aria-hidden="true" />
      {lens && (
        <svg className="glass-def" aria-hidden="true" width="0" height="0">
          <filter id={id} x="0" y="0" width={lens.w} height={lens.h} filterUnits="userSpaceOnUse" primitiveUnits="userSpaceOnUse" colorInterpolationFilters="sRGB">
            <feImage href={lens.url} x="0" y="0" width={lens.w} height={lens.h} preserveAspectRatio="none" result="m" />
            <feGaussianBlur in="SourceGraphic" stdDeviation={blur} result="s" />
            {[['r', 1], ['g', 0.9], ['b', 0.8]].map(([c, k], i) => [
              <feDisplacementMap key={c} in="s" in2="m" scale={depth * k} xChannelSelector="R" yChannelSelector="G" result={'d' + c} />,
              <feColorMatrix key={c + 'm'} in={'d' + c} result={c} type="matrix" values={[0, 1, 2].map(j => (j === i ? [0, 0, 0, 0, 0].map((_, q) => +(q === i)).join(' ') : '0 0 0 0 0')).join(' ') + ' 0 0 0 1 0'} />,
            ])}
            <feBlend in="r" in2="g" mode="screen" result="rg" /><feBlend in="rg" in2="b" mode="screen" />
          </filter>
        </svg>
      )}
      {children}
    </Tag>
  );
}
