// Fails if en/hi/mr translation files don't have exactly the same keys, or any value is empty.
import { readFileSync } from 'node:fs'
const langs = ['en', 'hi', 'mr']
const flat = (o, p = '') =>
  Object.entries(o).flatMap(([k, v]) => (typeof v === 'object' ? flat(v, p + k + '.') : [[p + k, v]]))
const files = Object.fromEntries(
  langs.map((l) => [l, new Map(flat(JSON.parse(readFileSync(new URL(`../src/i18n/${l}.json`, import.meta.url)))))]),
)
let errors = 0
for (const l of langs) {
  for (const k of files.en.keys()) if (!files[l].has(k)) { console.error(`${l}: missing key ${k}`); errors++ }
  for (const [k, v] of files[l]) {
    if (!files.en.has(k)) { console.error(`${l}: extra key ${k}`); errors++ }
    if (typeof v !== 'string' || !v.trim()) { console.error(`${l}: empty value ${k}`); errors++ }
  }
}
console.log(errors ? `i18n check FAILED (${errors})` : `i18n check OK: ${files.en.size} keys x ${langs.length} languages`)
process.exit(errors ? 1 : 0)
