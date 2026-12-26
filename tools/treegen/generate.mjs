// source config.sh && "$NODE" tools/treegen/generate.mjs assets/roseglade/plants.json build/roseglade/treegen
// Writes one TreeGen engine pack (TGE1) per recipe and seed by calling TreeGen's own createTree and enginePack (no browser).
import { readFileSync, writeFileSync, mkdirSync, existsSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { join } from 'node:path'
const TG = process.env.TREEGEN
if (!TG) throw Error('TREEGEN not set (source config.sh)')
const { createTree, speciesCatalog, sceneryCatalog, rockCatalog, variantRecipe } = await import('file://' + join(TG, 'src/index.js'))
const { enginePack } = await import('file://' + join(TG, 'editor/engine-pack.js'))
const version = JSON.parse(readFileSync(join(TG, 'package.json'))).version
const [plantsFile, out] = process.argv.slice(2)
const { plants } = JSON.parse(readFileSync(plantsFile))
const DEFAULT_RES = 512
const TRUNK_ROLES = new Set(['tree', 'wood'])   // TreeGen capsules on real trees (also dead ones); rocks, logs, stumps get a hull in Blender
const index = []
for (const p of plants) {
  const cat = [...speciesCatalog, ...sceneryCatalog, ...rockCatalog].find((s) => s.name === p.species)
  if (!cat) throw Error('unknown species ' + p.species)
  if (p.habit && !cat.variants.includes(p.habit)) throw Error(p.species + ' has no habit ' + p.habit)
  const habit = p.habit ? variantRecipe(cat, p.habit) : {}
  const resolution = p.resolution ?? DEFAULT_RES
  const collision = TRUNK_ROLES.has(p.role) && cat.isTree ? 'trunk' : 'none'
  for (const seed of p.seeds) {
    const lod = { profile: p.profile ?? 'game', count: 3, system: 'none', collision }
    const hash = createHash('sha256').update(JSON.stringify([version, p.species, habit, p.recipe ?? {}, seed, resolution, lod])).digest('hex')
    const dir = join(out, p.key); mkdirSync(dir, { recursive: true })
    const file = join(dir, seed + '.treegen')
    let meta
    if (existsSync(file) && existsSync(file + '.hash') && existsSync(file + '.json') && readFileSync(file + '.hash', 'utf8') === hash) {
      meta = JSON.parse(readFileSync(file + '.json'))
    } else {
      const tree = createTree({ species: p.species, seed, resolution, ...habit, ...(p.recipe ?? {}) })   // recipe: TreeGen fields, e.g. tips = flower colour
      const pack = enginePack(tree, lod, { flutterHz: 3 })
      const head = JSON.parse(new TextDecoder().decode(pack.subarray(8, 8 + new DataView(pack.buffer, pack.byteOffset).getUint32(4, true))))
      meta = { height: head.height, triangles: head.levels.map((l) => l.parts.reduce((s, q) => s + q.i / 3, 0)), capsules: head.capsules.length }
      writeFileSync(file, pack); writeFileSync(file + '.json', JSON.stringify(meta)); writeFileSync(file + '.hash', hash)
      tree.dispose?.()
    }
    index.push({ key: p.key, seed, species: p.species, role: p.role, habit: p.habit ?? 'natural', catalogHeight: cat.height, file: join(p.key, seed + '.treegen'), ...meta })
    console.log('TREEGEN', p.key, seed, meta.height.toFixed(2) + ' m', meta.triangles.join('/'), 'capsules', meta.capsules)
  }
}
writeFileSync(join(out, 'index.json'), JSON.stringify(index, null, 1))
console.log('GENERATE OK', index.length)
