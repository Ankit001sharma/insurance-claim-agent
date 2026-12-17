import { agentInfo } from '../lib/labels'
import { Chip } from './Chip'

export function AgentBadge({ agent }: { agent: string }) {
  const { name, tone } = agentInfo(agent)
  return <Chip tone={tone}>{name}</Chip>
}
