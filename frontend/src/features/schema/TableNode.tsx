// ER table node: header (name, row count, sample popover) and a column list with key/link/pii markers.
import { memo } from 'react'
import { Handle, Position, type NodeProps } from '@xyflow/react'
import { Key, LinkSimple, ShieldWarning, Table } from '@phosphor-icons/react'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { MAX_COLS } from './schemaLayout'
import { SampleRows } from './SampleRows'
import type { TableFlowNode } from './schemaTypes'

const fmt = (n: number) => (n >= 10_000 ? Intl.NumberFormat('en', { notation: 'compact' }).format(n) : n.toLocaleString())

function TableNodeImpl({ data, selected }: NodeProps<TableFlowNode>) {
  const { table, dsId, emphasis, hiCols, change, colChanges } = data
  const fks = new Map(table.foreign_keys.map((f) => [f.column, f]))
  const shown = table.columns.slice(0, MAX_COLS)
  return (
    <div className="er-node" data-emphasis={emphasis} data-change={change} data-selected={selected || undefined}>
      <Popover>
        <Tooltip>
          <TooltipTrigger asChild>
            <PopoverTrigger asChild>
              <button className="er-head" type="button">
                <Table className="er-head-ico" />
                <span className="er-name mono">{table.name}</span>
                {table.row_count != null && <span className="er-rows num">{fmt(table.row_count)}</span>}
              </button>
            </PopoverTrigger>
          </TooltipTrigger>
          <TooltipContent side="top" className="max-w-64">
            {table.description || `${table.columns.length} columns · click for sample rows`}
          </TooltipContent>
        </Tooltip>
        <PopoverContent className="er-pop nodrag nowheel" side="bottom" align="start">
          <p className="eyebrow">sample · {table.name}</p>
          <SampleRows dsId={dsId} table={table.name} />
        </PopoverContent>
      </Popover>
      <ul className="er-cols">
        {shown.map((c) => {
          const fk = fks.get(c.name)
          return (
            <li key={c.name} className="er-col" data-hi={hiCols.includes(c.name) || undefined} data-chg={colChanges[c.name]} data-pk={c.primary_key || undefined}>
              <Handle id={`${c.name}-t`} type="target" position={Position.Left} className="er-handle" isConnectable={false} />
              <span className="er-col-ico">
                {c.primary_key ? <Key className="er-pk" /> : fk ? <LinkSimple className="er-fk" /> : null}
              </span>
              <span className="er-col-name mono" title={c.description || undefined}>{c.name}</span>
              {c.pii && <ShieldWarning className="er-pii" aria-label="PII" />}
              {fk && <span className="er-ref mono" title={`→ ${fk.ref_table}.${fk.ref_column}`}>→ {fk.ref_table}</span>}
              <span className="er-type mono">{c.type.toLowerCase()}{c.nullable ? '' : '*'}</span>
              <Handle id={`${c.name}-s`} type="source" position={Position.Right} className="er-handle" isConnectable={false} />
            </li>
          )
        })}
        {table.columns.length > MAX_COLS && <li className="er-more mono">+{table.columns.length - MAX_COLS} more columns</li>}
      </ul>
    </div>
  )
}

export const TableNode = memo(TableNodeImpl)
