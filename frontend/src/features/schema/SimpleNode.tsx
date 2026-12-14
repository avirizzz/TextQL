// Plain-language table card: friendly name, what it holds, key fields as pickable chips, how it connects.
// Click the title to pick the whole table, or click fields to pick specific ones, then ask about them in chat.
import { memo } from 'react'
import { Handle, Position, type NodeProps } from '@xyflow/react'
import { CalendarBlank, Hash, TextAa, Table } from '@phosphor-icons/react'
import { useWorkspaceStore } from '@/stores/workspace'
import { CHANGE_LABEL, humanize } from './schemaChanges'
import type { TableFlowNode } from './schemaTypes'

export const MAX_FIELDS = 6

function kindOf(type: string, name: string) {
  const t = type.toLowerCase()
  if (/(_at|_on|_date|date|_time)$/i.test(name)) return { Icon: CalendarBlank, label: 'date' }
  if (/int|real|num|dec|float|double|money/.test(t)) return { Icon: Hash, label: 'number' }
  if (/date|time/.test(t)) return { Icon: CalendarBlank, label: 'date' }
  return { Icon: TextAa, label: 'text' }
}

function SimpleNodeImpl({ data, selected }: NodeProps<TableFlowNode>) {
  const { table, emphasis, change, colChanges, links, hiCols } = data
  const picked = useWorkspaceStore((s) => s.selection[table.name])
  const toggleTable = useWorkspaceStore((s) => s.toggleTable)
  const toggleColumn = useWorkspaceStore((s) => s.toggleColumn)
  const fkCols = new Set(table.foreign_keys.map((f) => f.column))
  const fields = table.columns.filter((c) => !c.primary_key && !fkCols.has(c.name))
  const shown = fields.slice(0, MAX_FIELDS)
  const whole = picked !== undefined && picked.length === 0
  return (
    <div className="sn-node" data-emphasis={emphasis} data-change={change} data-picked={picked !== undefined || undefined}
      data-selected={selected || undefined}>
      <Handle type="target" position={Position.Left} className="er-handle" isConnectable={false} />
      <button type="button" className="sn-top nodrag" data-on={whole || undefined} onClick={() => toggleTable(table.name)}
        title="Click to ask about the whole table" aria-pressed={whole}>
        <Table className="sn-ico" />
        <strong className="sn-name">{humanize(table.name)}</strong>
        {change && <span className="sn-tag" data-change={change}>{CHANGE_LABEL[change]}</span>}
      </button>
      <p className="sn-desc">{table.description || `Holds ${fields.length} kinds of information`}</p>
      <ul className="sn-rows nodrag nowheel" aria-label={`Fields of ${humanize(table.name)}`}>
        {shown.map((c) => {
          const { Icon, label } = kindOf(c.type, c.name)
          return (
            <li key={c.name}>
              <button type="button" className="sn-row" data-on={picked?.includes(c.name) || hiCols.includes(c.name) || undefined} data-chg={colChanges[c.name]}
                title={c.description || 'Click to ask about this field'} aria-pressed={picked?.includes(c.name) ?? false}
                onClick={() => toggleColumn(table.name, c.name)}>
                <Icon className="sn-row-ico" />
                <span className="sn-row-name">{humanize(c.name)}</span>
                <span className="sn-row-kind">{label}</span>
              </button>
            </li>
          )
        })}
        {fields.length > MAX_FIELDS && <li className="sn-more">+{fields.length - MAX_FIELDS} more fields (see ER view)</li>}
      </ul>
      <p className="sn-meta">
        {table.row_count != null && <span className="num">{table.row_count.toLocaleString()} records</span>}
        {links.length > 0 && <span>linked to {links.slice(0, 3).map(humanize).join(', ')}{links.length > 3 ? '…' : ''}</span>}
      </p>
      <Handle type="source" position={Position.Right} className="er-handle" isConnectable={false} />
    </div>
  )
}

export const SimpleNode = memo(SimpleNodeImpl)
