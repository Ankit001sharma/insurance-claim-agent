// Names for the API's types. All come from schema.d.ts, generated from the API (npm run api:types).
import type { components } from './schema'

type S = components['schemas']
export type CaseSummary = S['CaseSummary']
export type CaseDetail = S['CaseDetail']
export type NewCase = S['NewCase']
export type Facts = S['Facts']
export type Created = S['Created']
export type ProgressRow = S['ProgressRow']
export type NextDeadline = S['NextDeadline']
export type Deadline = S['Deadline']
export type ApprovalRow = S['ApprovalRow']
export type Health = S['Health']
export type JobStatus = CaseSummary['job_status']
