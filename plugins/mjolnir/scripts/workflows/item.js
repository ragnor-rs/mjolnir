export const meta = {
  name: 'mjolnir-item',
  description: "Run one claimed item's legs as a pipeline, from its tree to the merge ask (mjolnir schema § 50)",
  whenToUse: 'Started by the session holding an item claim, with the args orchestrate.py script prints; never by hand',
  phases: [
    { title: 'Implementation', detail: 'the implementing leg, its research workers and test writer dispatched for it' },
    { title: 'Gate', detail: 'the first finishing pass: the change opened or pushed to, and the host asked' },
    { title: 'Critics', detail: 'the reviewing leg, its critics dispatched for it' },
    { title: 'Goal', detail: "the goal read from the item's ledger, a return counted where it is open" },
  ],
}

// ⛔ Control flow only. Every word a leg is told is in `args`, printed by
// `orchestrate.py script` from the one statement of each leg, so this file
// carries no copy of a role's text. What it holds is the order, the reader
// list a leg may have dispatched for it, and the bounds.

const A = args
const READERS = A.readers
const LEG = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['handed_over', 'dispatch', 'ask', 'stopped'] },
    detail: { type: 'string' },
    dispatch: {
      type: 'array',
      items: {
        type: 'object',
        properties: { id: { type: 'string' }, agentType: { type: 'string' }, brief: { type: 'string' } },
        required: ['id', 'agentType', 'brief'],
      },
    },
    ask: { type: 'string' },
    change: { type: 'string' },
    head: { type: 'string' },
  },
  required: ['status', 'detail'],
}
const GOAL = {
  type: 'object',
  properties: {
    verdict: { type: 'string', enum: ['met', 'unread', 'return', 'stop'] },
    detail: { type: 'string' },
    brief: { type: 'string' },
  },
  required: ['verdict', 'detail'],
}

const journal = []

function said(value) {
  if (value === null || value === undefined) return 'returned nothing'
  return typeof value === 'string' ? value : JSON.stringify(value)
}

async function runLeg(leg, context) {
  let handed = ''
  // One entry more than the dispatches a leg may ask for, so the leg reads what its last
  // dispatch returned; a dispatch asked for past that is a stop, and nothing is dispatched.
  for (let round = 1; round <= A.max_rounds + 1; round++) {
    const prompt = [leg.prompt, context, handed ? 'What the subagents you asked for returned:\n' + handed : '']
      .filter(Boolean).join('\n\n')
    const r = await agent(prompt, { label: `${leg.key} ${round}`, phase: leg.phase, schema: LEG })
    if (!r) {
      journal.push({ leg: leg.key, round, status: 'stopped', detail: 'the agent returned nothing' })
      return { status: 'stopped', detail: `the ${leg.key} leg's agent returned nothing` }
    }
    journal.push({ leg: leg.key, round, status: r.status, detail: r.detail })
    if (r.status !== 'dispatch') return r
    if (round > A.max_rounds) break
    const asked = r.dispatch || []
    // ⛔ Only the readers the surface ships are dispatched for a leg. A leg asking
    // for any other type is answered with the refusal, and never with an agent
    // holding tools the reader would not.
    const back = await parallel(asked.map(d => () =>
      READERS.includes(d.agentType)
        ? agent(d.brief, { label: `${leg.key} ${d.id}`, phase: leg.phase, agentType: d.agentType })
        : Promise.resolve(`refused: ${d.agentType} is none of ${READERS.join(', ')}, the readers schema § 50 dispatches for a leg`)))
    for (let i = 0; i < asked.length; i++) {
      journal.push({ leg: leg.key, round, dispatched: asked[i].id, agentType: asked[i].agentType, returned: back[i] !== null })
    }
    handed = asked.map((d, i) => `--- ${d.id} (${d.agentType}) ---\n${said(back[i])}`).join('\n')
  }
  return { status: 'stopped', detail: `the ${leg.key} leg asked for subagents ${A.max_rounds} times without handing over` }
}

const by = {}
for (const leg of A.legs) by[leg.key] = leg
let context = ''
let change = A.change || ''
let head = ''

for (let pass = 0; pass <= A.budget; pass++) {
  for (const key of A.order) {
    const leg = by[key]
    const where = change ? `The change is ${change}${head ? ' at ' + head : ''}.` : ''
    const r = await runLeg(leg, [key === 'implement' ? context : '', where].filter(Boolean).join('\n\n'))
    if (r.change) change = r.change
    if (r.head) head = r.head
    if (r.status !== 'handed_over') {
      return { outcome: r.status, leg: key, detail: r.detail, ask: r.ask || '', change, head, passes: pass + 1, journal }
    }
  }
  const g = await agent(by.goal.prompt, { label: `goal ${pass + 1}`, phase: by.goal.phase, schema: GOAL })
  if (!g) {
    return { outcome: 'stopped', leg: 'goal', detail: 'the goal reading returned nothing', change, head, passes: pass + 1, journal }
  }
  journal.push({ leg: 'goal', pass: pass + 1, verdict: g.verdict, detail: g.detail })
  if (g.verdict === 'return') {
    context = g.brief || g.detail
    log(`return ${pass + 1}: the goal is open, the implementing leg is entered again`)
    continue
  }
  if (g.verdict === 'stop') {
    return { outcome: 'stopped', leg: 'goal', detail: g.detail, change, head, passes: pass + 1, journal }
  }
  return { outcome: 'merge_ask', goal: g.verdict, detail: g.detail, change, head, passes: pass + 1, journal }
}
return { outcome: 'stopped', leg: 'goal', detail: `more passes than the budget of ${A.budget} returns allows`, change, head, journal }
