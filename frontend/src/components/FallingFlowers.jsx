import { useMemo } from 'react'

const flowers = ['🌹', '🌼', '🌻', '🌷', '🌾']

export default function FallingFlowers() {
  const petals = useMemo(() => Array.from({ length: 23 }, (_, index) => ({
    id: index,
    left: `${(index * 37 + 11) % 100}%`,
    size: 12 + ((index * 7) % 11),
    duration: 8 + ((index * 13) % 9),
    delay: -((index * 3) % 16),
    rotation: (index * 47) % 360,
    opacity: 0.25 + (((index * 17) % 41) / 100),
    symbol: flowers[index % flowers.length],
    sway: `${12 + ((index * 5) % 24)}px`,
  })), [])

  return (
    <div className="fixed inset-0 overflow-hidden pointer-events-none z-0" aria-hidden="true">
      {petals.map((petal) => (
        <span
          key={petal.id}
          className="falling-flower"
          style={{
            left: petal.left,
            fontSize: `${petal.size}px`,
            opacity: petal.opacity,
            animationDuration: `${petal.duration}s`,
            animationDelay: `${petal.delay}s`,
            '--flower-rotation': `${petal.rotation}deg`,
            '--flower-sway': petal.sway,
          }}
        >
          {petal.symbol}
        </span>
      ))}
    </div>
  )
}
