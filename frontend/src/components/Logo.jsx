import { Gamepad2 } from 'lucide-react'

export default function Logo({ dark = false, size = 'md' }) {
  const big = size === 'lg'
  return (
    <div className="flex items-center gap-2.5">
      <span className={`flex items-center justify-center rounded-2xl bg-brand-blue text-white shadow-[0_3px_0_#1e3a8a] ${big ? 'h-12 w-12' : 'h-10 w-10'}`}>
        <Gamepad2 className={big ? 'h-7 w-7' : 'h-6 w-6'} aria-hidden />
      </span>
      <span className={`font-display font-black tracking-tight ${big ? 'text-4xl' : 'text-2xl'} ${dark ? 'text-white' : 'text-ink'}`}>
        Game<span className={dark ? 'text-play' : 'text-brand-blue'}>Sense</span>
      </span>
    </div>
  )
}
