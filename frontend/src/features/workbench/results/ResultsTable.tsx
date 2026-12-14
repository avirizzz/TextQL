// Virtualized, sortable, column-resizable result grid (TanStack Table v9 + Virtual).
import { useMemo, useRef } from 'react'
import {
  columnResizingFeature, columnSizingFeature, createColumnHelper, createSortedRowModel, rowSortingFeature,
  tableFeatures, useTable,
} from '@tanstack/react-table'
import { useVirtualizer } from '@tanstack/react-virtual'
import { ArrowDown, ArrowUp, Hash, TextT } from '@phosphor-icons/react'
import type { Cell, QueryResult } from '@/lib/types'
import { compareCells, inferKind } from './cellKinds'
import { CellValue } from './CellValue'
import './results.css'

const features = tableFeatures({
  rowSortingFeature,
  columnSizingFeature,
  columnResizingFeature,
  sortedRowModel: createSortedRowModel(),
})
interface RowData { n: number; cells: Cell[] }
const helper = createColumnHelper<typeof features, RowData>()
const ROW_H = 32
const NUM_W = 56

interface Props { result: QueryResult; page: number; pageSize: number }

export function ResultsTable({ result, page, pageSize }: Props) {
  const scrollRef = useRef<HTMLDivElement>(null)
  const kinds = useMemo(() => result.columns.map((_, i) => inferKind(result.rows, i)), [result])
  const data = useMemo<RowData[]>(() => result.rows.map((cells, n) => ({ n, cells })), [result])
  const columns = useMemo(
    () =>
      helper.columns(
        result.columns.map((name, i) =>
          helper.accessor((r) => r.cells[i], {
            id: `c${i}`,
            header: name,
            size: kinds[i] === 'number' ? 130 : 190,
            minSize: 60,
            sortFn: (a, b, id) => compareCells(a.getValue(id) as Cell, b.getValue(id) as Cell),
          }),
        ),
      ),
    [result, kinds],
  )
  const table = useTable({ features, columns, data, columnResizeMode: 'onChange' })
  const rows = table.getRowModel().rows.slice(page * pageSize, (page + 1) * pageSize)
  // eslint-disable-next-line react-hooks/incompatible-library -- virtualizer is only used locally
  const virt = useVirtualizer({
    count: rows.length,
    getScrollElement: () => scrollRef.current,
    estimateSize: () => ROW_H,
    overscan: 12,
  })
  const width = NUM_W + table.getAllLeafColumns().reduce((w, c) => w + c.getSize(), 0)

  return (
    <div className="rt-scroll" ref={scrollRef}>
      <div className="rt-grid" style={{ width }} role="table" aria-rowcount={rows.length}>
        <div className="rt-head" role="row">
          <div className="rt-hcell rt-num" role="columnheader">#</div>
          {table.getHeaderGroups()[0]?.headers.map((h) => {
            const i = Number(h.column.id.slice(1))
            const dir = h.column.getIsSorted()
            return (
              <div
                key={h.id} role="columnheader" className="rt-hcell" style={{ width: h.getSize() }}
                data-kind={kinds[i]} data-sorted={dir || undefined}
                onClick={h.column.getToggleSortingHandler()}
              >
                {kinds[i] === 'number' ? <Hash className="rt-ico" /> : <TextT className="rt-ico" />}
                <span className="rt-hname" title={result.columns[i]}>{result.columns[i]}</span>
                {dir === 'asc' && <ArrowUp className="rt-sort" />}
                {dir === 'desc' && <ArrowDown className="rt-sort" />}
                <span
                  className="rt-resize" data-active={h.column.getIsResizing() || undefined}
                  onClick={(e) => e.stopPropagation()} onMouseDown={h.getResizeHandler()} onTouchStart={h.getResizeHandler()}
                />
              </div>
            )
          })}
        </div>
        <div className="rt-body" style={{ height: virt.getTotalSize() }}>
          {virt.getVirtualItems().map((v) => {
            const row = rows[v.index]
            return (
              <div
                key={row.id} role="row" className="rt-row" data-odd={v.index % 2 || undefined}
                style={{ height: ROW_H, transform: `translateY(${v.start}px)` }}
              >
                <div className="rt-cell rt-num num" role="cell">{page * pageSize + v.index + 1}</div>
                {row.getAllCells().map((c) => {
                  const i = Number(c.column.id.slice(1))
                  return (
                    <div key={c.id} role="cell" className="rt-cell" data-kind={kinds[i]} style={{ width: c.column.getSize() }}>
                      <CellValue v={c.getValue() as Cell} kind={kinds[i]} />
                    </div>
                  )
                })}
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
