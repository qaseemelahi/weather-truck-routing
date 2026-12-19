import type { Level } from '../../api/types'
import { LEVEL_COLOR, LEVEL_LABEL } from '../../lib/risk'

export function LevelChip({ level }: { level: Level }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-sm">
      <span
        aria-hidden="true"
        className="size-2.5 rounded-full"
        style={{ backgroundColor: LEVEL_COLOR[level] }}
      />
      {LEVEL_LABEL[level]}
    </span>
  )
}
