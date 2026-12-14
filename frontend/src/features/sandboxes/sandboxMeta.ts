import {
  ChartLine, Cpu, Cube, Database, FileText, GraduationCap, ShoppingCart, Square, type Icon as PhosphorIcon,
} from '@phosphor-icons/react'

export const NAME_RE = /^[a-zA-Z0-9 -]{3,40}$/
export const NAME_HINT = '3-40 characters: letters, numbers, spaces and hyphens.'
export const IMPORT_ACCEPT = '.sql,.sqlite,.csv,.xlsx'
export const IMPORT_MAX_MB = 50

export function nameError(name: string): string | null {
  return NAME_RE.test(name) ? null : NAME_HINT
}

const ICONS: Record<string, PhosphorIcon> = {
  database: Database,
  school: GraduationCap,
  education: GraduationCap,
  retail: ShoppingCart,
  cart: ShoppingCart,
  chart: ChartLine,
  saas: ChartLine,
  cpu: Cpu,
  iot: Cpu,
  inventory: Cube,
  file: FileText,
  blank: Square,
}

export function templateIcon(icon: string, id = ''): PhosphorIcon {
  return ICONS[icon] ?? ICONS[id] ?? Database
}

/** Turn a filename into a valid sandbox name. */
export function nameFromFile(filename: string): string {
  const base = filename.replace(/\.[^.]+$/, '').replace(/[^a-zA-Z0-9 -]+/g, ' ').trim().slice(0, 40)
  return base.length >= 3 ? base : `${base} import`.trim().padEnd(3, 'x')
}
