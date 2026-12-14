export const ESC = '\x1b'
export const ANSI = new RegExp(`${ESC}\\[[0-9;?]*[ -/]*[@-~]|${ESC}\\][^\\x07]*\\x07`, 'g')
export const isPrintable = (c: string) => c >= ' ' && c !== '\x7f'
export const printable = (s: string) => [...s].filter(isPrintable).join('')

/** Escape sequences (after ESC) that map to simple editor actions. */
export const KEY_MAP: Record<string, 'up' | 'down' | 'right' | 'left' | 'home' | 'end' | 'del' | 'wordL' | 'wordR'> = {
  '[A': 'up', OA: 'up', '[B': 'down', OB: 'down', '[C': 'right', OC: 'right', '[D': 'left', OD: 'left',
  '[H': 'home', OH: 'home', '[1~': 'home', '[7~': 'home', '[F': 'end', OF: 'end', '[4~': 'end', '[8~': 'end',
  '[3~': 'del', '[1;5D': 'wordL', b: 'wordL', '[1;5C': 'wordR', f: 'wordR',
}
