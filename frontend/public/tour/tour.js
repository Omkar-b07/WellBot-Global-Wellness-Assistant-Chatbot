'use strict'
const el = id => document.getElementById(id)
function node(tag, text, className) {
  const item = document.createElement(tag)
  item.textContent = text
  if (className) item.className = className
  return item
}
function choices(id, labels, select) {
  const buttons = labels.map(label => node('button',label))
  buttons.forEach((button,i) => {
    button.onclick = () => {
      buttons.forEach(b => b.setAttribute('aria-pressed', String(b === button)))
      select(labels[i])
    }
    el(id).append(button)
  })
  buttons[0].click()
}
function theme(dark) {
  document.documentElement.classList.toggle('dark', dark)
  el('theme').setAttribute('aria-pressed',String(dark))
  el('theme').title = dark ? 'Use light theme' : 'Use dark theme'
}
theme(matchMedia('(prefers-color-scheme: dark)').matches)
el('theme').onclick = () => theme(!document.documentElement.classList.contains('dark'))

const roles = {
  Editor: 'Add a source and bilingual text. Submit a new version for review. The submitting editor cannot sign off on that revision.',
  Reviewer: 'An independent reviewer can reject or approve the submitted version. A match alone cannot authorize publication.',
  Analytics: 'Staff can inspect aggregate outcomes and response times. This simulation reads no user data and sends no feedback.'
}
choices('roles',Object.keys(roles),name => { el('policy').textContent = roles[name] })
const categories = {ask_symptom:'Symptoms',ask_prevention:'Prevention',ask_first_aid:'First aid',ask_wellness_tip:'Wellness tips'}
function replay() {
  const recordings = window.wellbotTraces
  const languages = ['English','Hindi','Hinglish']
  if (!languages.every(l => recordings[l].length === 3 && recordings[l].every(row =>
    row.kind === 'knowledge' && row.topic && categories[row.category] && Array.isArray(row.spans) &&
    Number.isFinite(row.confidence)))) throw Error('Invalid recording')
  let rows, turn, lang
  function show() {
    const row = rows[turn]
    const prev = rows[turn-1]
    const transition = !prev ? 'Topic detected' : row.topic !== prev.topic ? 'Topic changed' :
      row.category !== prev.category ? 'Category changed' : 'Topic retained'
    const prompt = node('p',row.prompt,'prompt')
    prompt.lang = lang === 'Hindi' ? 'hi' : lang === 'Hinglish' ? 'hi-Latn' : 'en'
    const label = node('div','WellBot','bot')
    const icon = document.createElement('img')
    icon.src = 'leaf.svg'
    icon.alt = ''
    icon.width = icon.height = 28
    label.prepend(icon)
    const result = node('p',categories[row.category]+' · '+row.topic,'result')
    el('sequence').replaceChildren(prompt,label,result,node('small','Review required · Answer withheld in normal mode'))
    if (prev) el('sequence').prepend(node('p','Previous turn  ·  '+prev.topic+' / '+categories[prev.category],'prior'))
    const fields = [['Raw intent',row.intent],['Confidence',(100*row.confidence).toFixed(1)+'%'],
      ['Condition span',row.spans.join(', ') || 'None'],['Resolved topic',row.topic],
      ['Category',categories[row.category]],['Context',transition]]
    el('trace').replaceChildren(...fields.map(([key,value]) => {
      const group = node('div','')
      group.append(node('dt',key),node('dd',value))
      return group
    }))
    el('position').textContent = 'Turn '+(turn+1)+' / '+rows.length
    el('back').disabled = turn === 0
    el('next').textContent = turn === rows.length-1 ? 'Replay ↻' : 'Next turn →'
  }
  choices('languages',languages,name => {
    lang = name
    rows = recordings[name]
    turn = 0
    show()
  })
  el('next').onclick = () => { turn = (turn+1)%rows.length; show() }
  el('back').onclick = () => { if(turn) { turn--; show() } }
  el('loading').hidden = true
  document.querySelector('.controls').hidden = false
}
try { replay() }
catch { el('loading').textContent = 'Recording unavailable. Reopen the complete tour folder with traces.js beside index.html. No online fallback is used.' }
