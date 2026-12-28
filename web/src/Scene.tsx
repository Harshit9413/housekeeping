/** Our own small hotel drawings. Decoration only: hidden from screen readers.
 *  Movement lives in index.css (.sc-*), and stops for people who ask for less motion. */
const WINDOWS = Array.from({ length: 15 }, (_, i) => ({ x: 128 + (i % 5) * 26, y: 52 + Math.floor(i / 5) * 28, i }))

function Hotel() {
  return (
    <>
      <defs>
        <linearGradient id="hotel-wall" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#7d5a62" /><stop offset=".55" stopColor="#c98f63" /><stop offset="1" stopColor="#f7cf8b" /></linearGradient>
        <linearGradient id="hotel-beam" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stopColor="#fde68a" stopOpacity=".55" /><stop offset="1" stopColor="#fde68a" stopOpacity="0" /></linearGradient>
      </defs>
      <path className="sc-beam" d="M112 160L62 0h44l18 160z" fill="url(#hotel-beam)" />
      <path className="sc-beam sc-right" d="M256 160L274 0h44l-50 160z" fill="url(#hotel-beam)" />
      <ellipse className="sc-glow" cx="190" cy="154" rx="120" ry="22" fill="#fbbf24" />
      <g fill="#fff">{[[24, 28], [70, 16], [98, 46], [270, 20], [352, 74], [40, 76]].map(([x, y], i) =>
        <circle key={i} className="sc-twinkle" style={{ animationDelay: `${i * 0.5}s` }} cx={x} cy={y} r="1.8" />)}</g>
      <g className="sc-drift" fill="#fff" opacity=".35"><ellipse cx="60" cy="52" rx="26" ry="8" /><ellipse cx="78" cy="46" rx="17" ry="9" /></g>
      <rect x="116" y="38" width="148" height="122" rx="4" fill="url(#hotel-wall)" />
      <rect x="110" y="32" width="160" height="10" rx="3" fill="#f2b56b" />
      <rect className="sc-glow" x="150" y="8" width="80" height="29" rx="10" fill="#fb7185" />
      <rect x="156" y="13" width="68" height="19" rx="4" fill="#be123c" />
      <text x="190" y="27" textAnchor="middle" fontSize="12" fontWeight="800" letterSpacing="2" fill="#fff">HOTEL</text>
      {WINDOWS.map(({ x, y, i }) => (
        <g key={i}><rect x={x} y={y} width="18" height="19" rx="2" fill="#33506b" />
          <rect className="sc-light" style={{ animationDelay: `${(i * 7) % 11 * 0.8}s` }} x={x} y={y} width="18" height="19" rx="2" fill="#fcd34d" /></g>
      ))}
      <rect x="176" y="136" width="28" height="24" fill="#fde68a" /><path d="M190 136v24" stroke="#7c4a21" strokeWidth="2" />
      <path d="M166 136l6-10h36l6 10z" fill="#be123c" />
      <g fill="#1f7a63"><circle cx="152" cy="150" r="9" /><circle cx="228" cy="150" r="9" /></g>
    </>
  )
}

function Room() {
  return (
    <>
      <path d="M0 130h380v30H0z" fill="#5b3a2c" />
      <rect x="34" y="22" width="76" height="70" rx="4" fill="#1b2a5e" />
      <circle className="sc-float" cx="90" cy="40" r="9" fill="#fef3c7" />
      <path d="M34 92V76l22-16 20 16 14-9 20 14v11z" fill="#0e1738" />
      <path className="sc-curtain" d="M26 16h22c2 30-4 54-12 84H26z" fill="#e8a35c" />
      <path className="sc-curtain sc-right" d="M118 16H96c-2 30 4 54 12 84h10z" fill="#e8a35c" />
      <path d="M22 16h100" stroke="#7c4a21" strokeWidth="4" strokeLinecap="round" />
      <rect x="160" y="60" width="150" height="62" rx="8" fill="#7c4a21" />
      <rect x="160" y="96" width="150" height="36" rx="6" fill="#fff" />
      <rect x="172" y="80" width="54" height="22" rx="9" fill="#fff" stroke="#e7d9c8" /><rect x="244" y="80" width="54" height="22" rx="9" fill="#fff" stroke="#e7d9c8" />
      <path className="sc-blanket" d="M156 104h158v30H156z" fill="#1a8272" />
      <path d="M166 132v12M304 132v12" stroke="#7c4a21" strokeWidth="6" />
      <circle className="sc-glow" cx="342" cy="78" r="28" fill="#fcd34d" />
      <path d="M330 82l5-18h14l5 18z" fill="#be123c" /><path d="M342 82v26" stroke="#7c4a21" strokeWidth="3" /><rect x="326" y="108" width="32" height="36" rx="3" fill="#a86a36" />
      <g fill="#f59e0b">{[[186, 48], [240, 36], [292, 50]].map(([x, y], i) => <path key={x} className="sc-twinkle" style={{ animationDelay: `${i * 0.7}s` }} d={`M${x} ${y - 8}l2 6 6 2-6 2-2 6-2-6-6-2 6-2z`} />)}</g>
    </>
  )
}

function Bell() {
  return (
    <>
      <path d="M0 126h380v34H0z" fill="#a86a36" /><path d="M0 126h380v7H0z" fill="#7c4a21" />
      <g className="sc-ring"><path d="M150 112a40 40 0 0 1 80 0z" fill="#fbbf24" /><path d="M164 104a28 28 0 0 1 20-24" stroke="#fff" strokeWidth="4" strokeLinecap="round" fill="none" opacity=".7" /><rect x="184" y="60" width="12" height="13" rx="4" fill="#b45309" /></g>
      <rect x="140" y="112" width="100" height="14" rx="6" fill="#b45309" />
      <g className="sc-twinkle" stroke="#fbbf24" strokeWidth="4" strokeLinecap="round"><path d="M130 68l-14-10M250 68l14-10M190 46V30" /></g>
      <g><rect x="268" y="92" width="76" height="34" rx="5" fill="#fff" /><path d="M268 103h76M268 114h76" stroke="#5cbfa8" strokeWidth="4" /></g>
      <g className="sc-float"><rect x="40" y="52" width="58" height="58" rx="8" fill="#fff" /><g fill="#0d463f"><path d="M48 60h16v16H48zM74 60h16v16H74zM48 86h16v16H48zM74 86h6v6h-6zM84 96h6v6h-6zM84 84h6v6h-6zM74 97h5v5h-5z" /></g><g fill="#fff"><path d="M53 65h6v6h-6zM79 65h6v6h-6zM53 91h6v6h-6z" /></g></g>
    </>
  )
}

function Wash() {
  return (
    <>
      <path d="M0 140h380v20H0z" fill="#2c6680" />
      <rect x="138" y="28" width="104" height="116" rx="10" fill="#fff" stroke="#c5d5de" strokeWidth="2" />
      <path d="M138 52h104" stroke="#c5d5de" strokeWidth="2" /><circle cx="156" cy="40" r="5" fill="#be123c" /><rect x="188" y="35" width="42" height="10" rx="4" fill="#5cbfa8" />
      <circle cx="190" cy="98" r="37" fill="#33506b" /><circle cx="190" cy="98" r="29" fill="#8fd3f0" />
      <g className="sc-spin"><path d="M168 98c4-18 18-22 24-18s-2 14 10 14 12 12 2 18-34 4-36-14z" fill="#fff" /><path d="M182 112c8-4 18 0 22-8 4 10-10 20-22 8z" fill="#f59e0b" /></g>
      <g fill="#fff" stroke="#8fd3f0" strokeWidth="2">{[[258, 90, 7], [274, 66, 5], [120, 80, 6], [104, 58, 4], [264, 40, 4]].map(([x, y, r], i) => <circle key={i} className="sc-float" style={{ animationDelay: `${i * 0.6}s` }} cx={x} cy={y} r={r} />)}</g>
      <g><rect x="28" y="122" width="78" height="18" rx="8" fill="#f59e0b" /><rect x="32" y="104" width="70" height="18" rx="8" fill="#fff" /><rect x="28" y="86" width="78" height="18" rx="8" fill="#1a8272" /></g>
      <g><path d="M284 100h76l-9 40h-58z" fill="#e8a35c" /><path d="M290 100c4-18 22-16 28-6 8-14 30-10 34 6z" fill="#fff" /></g>
    </>
  )
}

function Tools() {
  return (
    <>
      <path d="M0 138h380v22H0z" fill="#3b4f73" />
      <rect x="232" y="22" width="76" height="116" rx="4" fill="#a86a36" /><rect x="240" y="30" width="60" height="100" rx="3" fill="#c08550" /><circle cx="292" cy="86" r="4" fill="#fbbf24" />
      <rect x="254" y="42" width="32" height="18" rx="3" fill="#fff" /><path d="M262 51h16" stroke="#0d463f" strokeWidth="4" />
      <rect x="66" y="92" width="104" height="48" rx="7" fill="#be123c" /><path d="M98 92V80h40v12" fill="none" stroke="#881337" strokeWidth="7" /><path d="M66 110h104" stroke="#881337" strokeWidth="4" /><rect x="110" y="104" width="16" height="13" rx="3" fill="#fbbf24" />
      <g className="sc-turn"><path d="M196 34a17 17 0 1 0 14 26l-14-3-4-10z" fill="#64748b" /><path d="M202 60l24 40" stroke="#64748b" strokeWidth="10" strokeLinecap="round" /></g>
      <g className="sc-glow" ><circle cx="40" cy="44" r="24" fill="#fcd34d" /></g><path d="M40 0v24" stroke="#475569" strokeWidth="3" /><path d="M28 42a12 12 0 1 1 24 0c0 6-5 8-5 14H33c0-6-5-8-5-14z" fill="#fde68a" stroke="#b45309" strokeWidth="2" />
    </>
  )
}

function Suitcase() {
  return (
    <>
      <path d="M0 138h380v22H0z" fill="#6b3f8f" />
      <path d="M166 44V28h48v16" fill="none" stroke="#5b2a86" strokeWidth="7" />
      <rect x="124" y="44" width="132" height="92" rx="12" fill="#7c3aed" /><path d="M150 44v92M230 44v92" stroke="#5b2a86" strokeWidth="6" />
      <circle cx="190" cy="78" r="13" fill="#fbbf24" /><path d="M176 108l14-8 14 8" stroke="#fff" strokeWidth="5" fill="none" strokeLinecap="round" />
      <circle cx="146" cy="140" r="6" fill="#33264a" /><circle cx="234" cy="140" r="6" fill="#33264a" />
      <g className="sc-search"><circle cx="286" cy="72" r="25" fill="#fff" fillOpacity=".7" stroke="#33506b" strokeWidth="7" /><path d="M304 91l22 24" stroke="#33506b" strokeWidth="10" strokeLinecap="round" /></g>
      <g className="sc-float" fill="none" stroke="#b45309" strokeWidth="6"><circle cx="54" cy="62" r="13" /><path d="M67 62h36M90 62v12M101 62v9" /></g>
      <path d="M44 138c0-22 8-32 24-32h10c14 0 20 12 20 32z" fill="#f59e0b" />
    </>
  )
}

const SCENES = { hotel: Hotel, room: Room, bell: Bell, wash: Wash, tools: Tools, suitcase: Suitcase }
export type SceneName = keyof typeof SCENES

export default function Scene({ name, className = '' }: { name: SceneName; className?: string }) {
  const Drawing = SCENES[name]
  return <svg viewBox="0 0 380 160" className={className} aria-hidden="true" focusable="false"><Drawing /></svg>
}

// The city behind every Stage: fixed sizes, so the server and the browser draw the same picture.
const BLOCKS = Array.from({ length: 22 }, (_, i) => ({ x: i * 56 - 8, w: 40 + (i * 13) % 17, h: 38 + (i * 37) % 74 }))

export function Skyline() {
  return (
    <svg viewBox="0 0 1200 160" preserveAspectRatio="xMidYMax slice" className="skyline" aria-hidden="true" focusable="false">
      <g className="far" fill="#fff" opacity=".1">{BLOCKS.map(({ x, w, h }) => <rect key={x} x={x - 26} y={138 - h} width={w + 8} height={h + 40} />)}</g>
      <g className="near">{BLOCKS.map(({ x, w, h }, i) => (
        <g key={x}>
          <rect x={x} y={160 - h * 0.8} width={w} height={h} fill="#04101f" opacity=".72" />
          {[0, 1, 2, 3].filter((k) => (i + k) % 3 && k * 14 < h * 0.8 - 16).map((k) => (
            <rect key={k} className={(i + k) % 5 ? undefined : 'sc-twinkle'} style={{ animationDelay: `${k * 0.9}s` }}
              x={x + 8 + ((i + k) % 3) * 9} y={168 - h * 0.8 + k * 14} width="5" height="7" fill="#fcd34d" opacity=".75" />))}
        </g>))}</g>
    </svg>
  )
}
