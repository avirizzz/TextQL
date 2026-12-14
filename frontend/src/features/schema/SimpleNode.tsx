// Plain-language table card for non-technical users: a friendly name, what it holds and how it connects.
import { memo } from 'react'
import { Handle, Position, type NodeProps } from '@xyflow/react'
import { Table } from '@phosphor-icons/react'
import { CHANGE_LABEL, humanize } from './schemaChanges'
import type { TableFlowNode } from './schemaTypes'

function SimpleNodeImpl({ data, selected }: NodeProps<TableFlowNode>) {
  const { table, emphasis, change, links } = data
  const fields = table.columns.filter((c) => !c.primary_key && !table.foreign_keys.some((f) => f.column === c.name))
  return (
    <div className="sn-node" data-emphasis={emphasis} data-change={change} data-selected={selected || undefined}>
      <Handle type="target" position={Position.Left} className="er-handle" isConnectable={false} />
      <div className="sn-top">
        <Table className="sn-ico" />
        <strong className="sn-name">{humanize(table.name)}</strong>
        {change && <span className="sn-tag" data-change={change}>{CHANGE_LABEL[change]}</span>}
      </div>
      <p className="sn-desc">{table.description || `Holds ${fields.length} kinds of information`}</p>
      <p className="sn-meta">
        {table.row_count != null && <span className="num">{table.row_count.toLocaleString()} records</span>}
        {links.length > 0 && <span>linked to {links.slice(0, 3).map(humanize).join(', ')}{links.length > 3 ? '…' : ''}</span>}
      </p>
      <Handle type="source" position={Position.Right} className="er-handle" isConnectable={false} />
    </div>
  )
}

export const SimpleNode = memo(SimpleNodeImpl)
