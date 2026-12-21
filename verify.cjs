const fs = require('node:fs')
const path = require('node:path')
const {execFileSync} = require('node:child_process')
const root = __dirname
const index = fs.readFileSync(path.join(root, 'README.md'), 'utf8')
const tools = fs.readdirSync(root, {withFileTypes:true})
  .filter(e => e.isDirectory() && /^\d{4}-\d{2}-\d{2}-/.test(e.name)).map(e=>e.name)
if (!tools.length) throw Error('No tool folders')
for (const match of index.matchAll(/\]\(\.\/(\d{4}-\d{2}-\d{2}-[^/)]+)\/?\)/g)) {
  if (!tools.includes(match[1])) throw Error('Broken index link: '+match[1])
}
for (const name of tools) {
  console.log(name)
  if (!index.includes('](./'+name+'/)')) throw Error('Missing index entry: '+name)
  const dir = path.join(root,name)
  if (!fs.readFileSync(path.join(dir,'README.md'),'utf8').trim()) throw Error('Empty README: '+name)
  execFileSync(process.execPath,['test.cjs'],{cwd:dir,stdio:'inherit',timeout:20000})
}
console.log('Verified '+tools.length+' tools')
