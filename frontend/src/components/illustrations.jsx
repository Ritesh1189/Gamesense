// Hand-drawn SVG scenes for the three streams and thumbnails for the four games.
// All decorative (aria-hidden): the adjacent text carries the meaning.
import Sprite from '../games/Science/SuperAlgebrawl/Sprite'

const common = { 'aria-hidden': true, focusable: 'false' }

export function ScienceArt({ className = '' }) {
  return (
    <svg viewBox="0 0 200 150" className={className} {...common}>
      <defs>
        <linearGradient id="sci-liq" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#38bdf8" /><stop offset="1" stopColor="#2563eb" /></linearGradient>
      </defs>
      <circle cx="100" cy="78" r="66" fill="#bfdbfe" opacity=".55" />
      <g fill="none" stroke="#2563eb" strokeWidth="3" opacity=".85">
        <ellipse cx="100" cy="60" rx="52" ry="18" />
        <ellipse cx="100" cy="60" rx="52" ry="18" transform="rotate(60 100 60)" />
        <ellipse cx="100" cy="60" rx="52" ry="18" transform="rotate(-60 100 60)" />
      </g>
      <circle cx="100" cy="60" r="9" fill="#f59e0b" />
      <circle cx="148" cy="48" r="5" fill="#ec4899" /><circle cx="64" cy="82" r="5" fill="#ec4899" /><circle cx="116" cy="102" r="5" fill="#ec4899" />
      <path d="M82 96h36l22 40a8 8 0 0 1-7 12H67a8 8 0 0 1-7-12z" fill="#fff" stroke="#1e3a8a" strokeWidth="4" strokeLinejoin="round" />
      <path d="M69 128h62l9 8a8 8 0 0 1-7 12H67a8 8 0 0 1-7-12z" fill="url(#sci-liq)" />
      <rect x="86" y="88" width="28" height="10" rx="4" fill="#fff" stroke="#1e3a8a" strokeWidth="4" />
      <circle cx="92" cy="122" r="4" fill="#fff" opacity=".8" /><circle cx="106" cy="114" r="3" fill="#fff" opacity=".8" />
    </svg>
  )
}

export function CommerceArt({ className = '' }) {
  return (
    <svg viewBox="0 0 200 150" className={className} {...common}>
      <circle cx="100" cy="78" r="66" fill="#fde68a" opacity=".6" />
      <rect x="42" y="96" width="30" height="42" rx="7" fill="#fbbf24" stroke="#92400e" strokeWidth="4" />
      <rect x="85" y="72" width="30" height="66" rx="7" fill="#f59e0b" stroke="#92400e" strokeWidth="4" />
      <rect x="128" y="44" width="30" height="94" rx="7" fill="#d97706" stroke="#92400e" strokeWidth="4" />
      <path d="M40 74l38-26 30 14 50-40" fill="none" stroke="#ec4899" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M142 20h24v24" fill="none" stroke="#ec4899" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="56" cy="34" r="16" fill="#fff" stroke="#92400e" strokeWidth="4" />
      <text x="56" y="41" textAnchor="middle" fontSize="20" fontWeight="900" fill="#92400e" fontFamily="Nunito Variable, sans-serif">₹</text>
    </svg>
  )
}

export function ArtsArt({ className = '' }) {
  return (
    <svg viewBox="0 0 200 150" className={className} {...common}>
      <circle cx="100" cy="78" r="66" fill="#ddd6fe" opacity=".6" />
      <path d="M96 30c-38 0-66 24-66 52 0 22 18 36 40 34 12-1 14 8 8 16-4 8 2 16 16 16 40 0 68-26 68-62S142 30 96 30z" fill="#fff" stroke="#4c1d95" strokeWidth="4" strokeLinejoin="round" />
      <circle cx="70" cy="62" r="9" fill="#2563eb" /><circle cx="98" cy="50" r="9" fill="#ec4899" />
      <circle cx="128" cy="60" r="9" fill="#f59e0b" /><circle cx="58" cy="92" r="9" fill="#10b981" />
      <g transform="rotate(38 150 96)">
        <rect x="140" y="30" width="16" height="78" rx="8" fill="#a78bfa" stroke="#4c1d95" strokeWidth="4" />
        <path d="M140 108h16l-3 24a5 5 0 0 1-10 0z" fill="#4c1d95" />
      </g>
      <path d="M162 24l3 8 8 3-8 3-3 8-3-8-8-3 8-3z" fill="#f59e0b" />
      <path d="M36 40l2 5 5 2-5 2-2 5-2-5-5-2 5-2z" fill="#ec4899" />
    </svg>
  )
}

// ---- Game thumbnails (each game keeps its own visual identity) ----
export function TubeThumb({ className = '' }) {
  const tubes = [['#ef4444', '#2563eb', '#84cc16'], ['#2563eb', '#84cc16'], ['#84cc16', '#ef4444', '#ef4444'], []]
  return (
    <div className={`flex items-center justify-center overflow-hidden rounded-2xl ${className}`} style={{ background: "#ccfbf1" }} aria-hidden>
      <svg viewBox="0 0 160 100" className="h-full w-auto" {...common}>
      <rect x="0" y="82" width="160" height="18" fill="#d6b88a" opacity=".6" />
      {tubes.map((layers, i) => (
        <g key={i} transform={`translate(${22 + i * 34} 14)`}>
          <rect width="24" height="68" rx="10" fill="#fff" fillOpacity=".7" stroke="#0f766e" strokeWidth="3" />
          {layers.map((c, k) => <rect key={k} x="3" y={64 - (k + 1) * 14} width="18" height="14" rx="3" fill={c} />)}
        </g>
      ))}
      </svg>
    </div>
  )
}

export function PixelThumb({ className = '' }) {
  return (
    <div className={`flex items-end justify-center gap-3 rounded-2xl bg-gradient-to-b from-indigo-950 to-purple-800 pb-2 ${className}`} aria-hidden>
      <Sprite name="KING" scale={5} flip />
      <Sprite name="MOUSE" scale={4} flip />
      <span className="mb-1 text-xl font-black text-amber-300">24</span>
      <Sprite name="BLOB" scale={5} />
    </div>
  )
}

export function ShopThumb({ className = '' }) {
  return (
    <div className={`flex items-center justify-center overflow-hidden rounded-2xl ${className}`} style={{ background: "#fef3c7" }} aria-hidden>
      <svg viewBox="0 0 160 100" className="h-full w-auto" {...common}>
      {Array.from({ length: 6 }, (_, i) => <rect key={i} x={20 + i * 20} y="14" width="20" height="22" fill={i % 2 ? '#fff' : '#ef4444'} />)}
      <path d="M20 36q10 12 20 0q10 12 20 0q10 12 20 0q10 12 20 0q10 12 20 0q10 12 20 0" fill="none" stroke="#b91c1c" strokeWidth="3" />
      <rect x="28" y="62" width="104" height="8" rx="3" fill="#92400e" />
      {[['#60a5fa', 36], ['#f59e0b', 62], ['#34d399', 88], ['#f472b6', 112]].map(([c, x]) => <rect key={x} x={x} y="46" width="14" height="16" rx="4" fill={c} stroke="#374151" strokeWidth="2" />)}
      <rect x="28" y="70" width="104" height="22" rx="4" fill="#d97706" />
      <text x="80" y="86" textAnchor="middle" fontSize="14" fontWeight="900" fill="#fff7ed" fontFamily="Nunito Variable, sans-serif">₹ ₹ ₹</text>
      </svg>
    </div>
  )
}

export function NewsThumb({ className = '' }) {
  return (
    <div className={`flex items-center justify-center overflow-hidden rounded-2xl ${className}`} style={{ background: "#f3ead2" }} aria-hidden>
      <svg viewBox="0 0 160 100" className="h-full w-auto" {...common}>
      <rect x="22" y="12" width="116" height="78" rx="4" fill="#fffdf6" stroke="#6b5a2b" strokeWidth="3" />
      <text x="80" y="29" textAnchor="middle" fontSize="13" fontWeight="900" fill="#1d1a14" fontFamily="Georgia, serif">THE TIMES</text>
      <rect x="30" y="34" width="100" height="2" fill="#1d1a14" />
      <rect x="30" y="40" width="64" height="9" rx="2" fill="#1d1a14" />
      <rect x="98" y="40" width="32" height="26" rx="3" fill="#cbd5e1" />
      {[56, 62, 68, 74, 80].map((y, i) => <rect key={y} x="30" y={y} width={i % 2 ? 58 : 64} height="3" rx="1.5" fill="#94a3b8" />)}
      <circle cx="132" cy="22" r="9" fill="#dc2626" /><path d="M132 17v6M132 26v1" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" />
      </svg>
    </div>
  )
}

export function GameMascot({ className = '' }) {
  // A friendly game-controller buddy used on the login screen.
  return (
    <svg viewBox="0 0 220 160" className={className} {...common}>
      <ellipse cx="110" cy="146" rx="70" ry="9" fill="#1e3a8a" opacity=".25" />
      <path d="M40 66c0-22 18-34 40-34h60c22 0 40 12 40 34 0 24-6 62-26 62-12 0-16-14-30-14H96c-14 0-18 14-30 14-20 0-26-38-26-62z" fill="#fff" stroke="#1e3a8a" strokeWidth="5" strokeLinejoin="round" />
      <rect x="64" y="58" width="30" height="9" rx="4.5" fill="#2563eb" /><rect x="74.5" y="47.5" width="9" height="30" rx="4.5" fill="#2563eb" />
      <circle cx="140" cy="54" r="7" fill="#ec4899" /><circle cx="158" cy="68" r="7" fill="#f59e0b" /><circle cx="122" cy="68" r="7" fill="#10b981" /><circle cx="140" cy="82" r="7" fill="#7c3aed" />
      <circle cx="96" cy="100" r="4.5" fill="#1e3a8a" /><circle cx="124" cy="100" r="4.5" fill="#1e3a8a" />
      <path d="M100 110q10 9 20 0" fill="none" stroke="#1e3a8a" strokeWidth="4" strokeLinecap="round" />
    </svg>
  )
}
