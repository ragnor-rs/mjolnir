export const meta = {
  name: 'milestone',
  description: "Run one link of a grouping's chain: the claimed items' pipelines side by side, never more than the width, each to its first ask (mjolnir schema § 51)",
  whenToUse: 'Started by the session running a grouping as a set, with the args milestone.py script prints; never by hand',
  phases: [
    { title: 'Implementation', detail: "each item's implementing leg, its research workers and test writer dispatched for it" },
    { title: 'Tests', detail: 'where several attempts run: the tests every attempt is graded by, written once in the claim tree' },
    { title: 'Attempts', detail: "where several attempts run: the cut, one implementing leg per attempt tree, and the settling that grades them by the ledger's checks" },
    { title: 'Gate', detail: "each item's first finishing pass: the change opened or pushed to, and the host asked" },
    { title: 'Critics', detail: "each item's reviewing leg, its critics dispatched for it" },
    { title: 'Goal', detail: "each item's goal read from its ledger, a return counted where it is open" },
  ],
}

// ⛔ Control flow only, as in item.js. Every word a leg is told is in `args`, printed by
// `milestone.py script` from the one statement of each leg, so this file carries no copy of a
// role's text. What it adds to item.js is the link: the items handed, held to the width, run side
// by side, and every one's outcome handed back so the session puts each ask itself. ⛔ A workflow
// takes no input once it runs, so a link ends at the first ask of every item it carries, and the
// next link is a new workflow. ⛔ No deploy, release or acceptance is entered here: those are the
// person's acts, after the grouping's QA.

// --- the item pipeline: begin. ⛔ Held byte for byte in milestone.js, which runs several of
// these side by side; `orchestrate.py --self-test` fails where the two copies differ.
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
const COMMAND = {
  type: 'object',
  properties: {
    ok: { type: 'boolean' },
    detail: { type: 'string' },
    winner: { type: 'number' },
  },
  required: ['ok', 'detail'],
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

async function pipeline(A) {
  const READERS = A.readers
  // A tag names the item in every label where several pipelines share one run.
  const tag = A.tag ? `${A.tag} ` : ''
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
      const r = await agent(prompt, { label: `${tag}${leg.key} ${round}`, phase: leg.phase, schema: LEG })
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
          ? agent(d.brief, { label: `${tag}${leg.key} ${d.id}`, phase: leg.phase, agentType: d.agentType })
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

  async function runCommand(step) {
    const leg = by[step]
    const r = await agent(leg.prompt, { label: `${tag}${step}`, phase: leg.phase, schema: COMMAND })
    journal.push({ leg: step, ok: Boolean(r && r.ok), detail: r ? r.detail : 'returned nothing' })
    return r
  }

  // Several attempts, on the first pass only: the tests written once, the trees cut, one
  // implementing leg per tree side by side, and the settling. ⛔ Every attempt tree is cut by
  // mjolnir's own command and named in its leg's prompt; no agent here is started with an isolation
  // of the runtime's, whose trees branch from the default branch rather than from the claim.
  // ⛔ The settling runs whatever the attempts returned. A settling that refuses keeps the trees for
  // the person, and `orchestrate.py discard` or the claim's release is what removes them then.
  async function runAttempts() {
    log(A.spend)
    const t = await runLeg(by.tests, '')
    if (t.status !== 'handed_over') return { ...t, leg: 'tests' }
    const c = await runCommand('cut')
    if (!c || !c.ok) return { status: 'stopped', leg: 'cut', detail: c ? c.detail : 'the cut returned nothing' }
    const ran = await parallel(A.attempt_legs.map(leg => () => runLeg(leg, '')))
    const s = await runCommand('settle')
    if (!s || !s.ok) return { status: 'stopped', leg: 'settle', detail: s ? s.detail : 'the settling returned nothing' }
    const won = A.attempt_legs.findIndex(leg => leg.number === s.winner)
    const r = won >= 0 ? ran[won] : null
    if (!r) return { status: 'stopped', leg: 'settle', detail: `the settling named attempt ${s.winner}, which no leg carried` }
    // The winner's own return stands: an attempt that asked or stopped carried its work this far
    // and no further, and the losers' returns went with their trees.
    return { ...r, leg: `attempt-${s.winner}` }
  }

  for (let pass = 0; pass <= A.budget; pass++) {
    for (const key of A.order) {
      const leg = by[key]
      const where = change ? `The change is ${change}${head ? ' at ' + head : ''}.` : ''
      // Attempts are the first implementation only: never over a change already open.
      const r = key === 'implement' && pass === 0 && A.attempts > 1 && !A.change
        ? await runAttempts()
        : await runLeg(leg, [key === 'implement' ? context : '', where].filter(Boolean).join('\n\n'))
      if (r.change) change = r.change
      if (r.head) head = r.head
      if (r.status !== 'handed_over') {
        return { outcome: r.status, leg: r.leg || key, detail: r.detail, ask: r.ask || '', change, head, passes: pass + 1, journal }
      }
    }
    const g = await agent(by.goal.prompt, { label: `${tag}goal ${pass + 1}`, phase: by.goal.phase, schema: GOAL })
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
}
// --- the item pipeline: end

const A = args
const items = Array.isArray(A.items) ? A.items : []
// ⛔ The width is held here as well as where the arguments are printed: a link handed more items
// than its width starts none of them, rather than the first `width` of them chosen by position.
if (!Number.isInteger(A.width) || A.width < 1) {
  return { outcome: 'stopped', detail: `the width ${A.width} is no whole number of one or more; no pipeline was started`, items: [] }
}
if (items.length === 0) {
  return { outcome: 'stopped', detail: 'no item was handed to this link; no pipeline was started', items: [] }
}
if (items.length > A.width) {
  return { outcome: 'stopped', detail: `${items.length} items were handed and the width is ${A.width}; no pipeline was started`, items: [] }
}
log(`${A.grouping} ${A.value}: ${items.length} item pipeline(s) side by side, width ${A.width}`)
const ran = await parallel(items.map(one => () => pipeline(one.args)))
return {
  outcome: 'link',
  grouping: A.grouping,
  value: A.value,
  width: A.width,
  items: items.map((one, i) => ({ item: one.item, ...(ran[i] || { outcome: 'stopped', detail: 'the pipeline returned nothing' }) })),
}
