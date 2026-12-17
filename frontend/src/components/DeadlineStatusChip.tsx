import type { Deadline } from '../api/types'
import { Chip } from './Chip'

const plural = (n: number | null | undefined, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

/** Open with days left / met / missed / overdue with days late. Days are counted by the API. */
export function DeadlineStatusChip({ deadline }: { deadline: Pick<Deadline, 'status' | 'days_left' | 'days_late'> }) {
  switch (deadline.status) {
    case 'open':
      return (
        <Chip tone={(deadline.days_left ?? 99) < 30 ? 'amber' : 'blue'}>
          {deadline.days_left === 0 ? 'Due today' : `${plural(deadline.days_left, 'day')} left`}
        </Chip>
      )
    case 'overdue':
      return <Chip tone="red">Overdue by {plural(deadline.days_late, 'day')}</Chip>
    case 'met':
      return <Chip tone="green">Met</Chip>
    case 'missed':
      return <Chip tone="red">Missed by {plural(deadline.days_late, 'day')}</Chip>
  }
}
