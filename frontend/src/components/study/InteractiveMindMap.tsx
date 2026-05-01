'use client'

import { useMemo, useState } from 'react'
import { ChevronDown, ChevronRight, Download, FileJson, Network } from 'lucide-react'

import { MindMapData, MindMapNode } from '@/lib/api/study'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import { downloadFile } from '@/lib/utils/export-utils'

interface MindMapTreeProps {
  node: MindMapNode
  depth?: number
}

function toMermaid(data: MindMapData) {
  const lines = ['mindmap']

  function walk(node: MindMapNode, depth = 1) {
    lines.push(`${'  '.repeat(depth)}${node.label.replace(/"/g, "'")}`)
    node.children?.forEach((child) => walk(child, depth + 1))
  }

  walk(data.rootNode)
  return lines.join('\n')
}

function collectRows(node: MindMapNode, depth = 0): Array<{ label: string; depth: number }> {
  return [
    { label: node.label, depth },
    ...(node.children ?? []).flatMap((child) => collectRows(child, depth + 1)),
  ]
}

function exportPng(data: MindMapData) {
  const rows = collectRows(data.rootNode)
  const width = 1200
  const rowHeight = 44
  const height = Math.max(260, 120 + rows.length * rowHeight)
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, width, height)
  ctx.fillStyle = '#111827'
  ctx.font = '700 28px system-ui, sans-serif'
  ctx.fillText(data.title || '思维导图', 48, 58)
  ctx.font = '16px system-ui, sans-serif'

  rows.forEach((row, index) => {
    const y = 106 + index * rowHeight
    const x = 56 + row.depth * 42
    ctx.fillStyle = row.depth === 0 ? '#2563eb' : '#6b7280'
    ctx.beginPath()
    ctx.arc(x, y - 6, row.depth === 0 ? 7 : 4, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = row.depth === 0 ? '#111827' : '#374151'
    ctx.font = `${row.depth === 0 ? 700 : 500} 18px system-ui, sans-serif`
    ctx.fillText(row.label, x + 18, y)
  })

  const link = document.createElement('a')
  link.download = `${data.title || 'mind-map'}.png`
  link.href = canvas.toDataURL('image/png')
  link.click()
}

function MindMapTree({ node, depth = 0 }: MindMapTreeProps) {
  const [isExpanded, setIsExpanded] = useState(true)
  const hasChildren = Boolean(node.children?.length)
  const refs = node.metadata?.chunkIds ?? []
  const timeRange = node.metadata?.timeRange

  return (
    <div className="flex flex-col">
      <div
        className={cn(
          'group flex items-start gap-2 rounded-md px-2 py-2 transition-colors',
          depth === 0 ? 'border bg-primary/5' : 'hover:bg-accent/50'
        )}
      >
        <div className="mt-0.5 flex items-center">
          {hasChildren ? (
            <button
              type="button"
              onClick={() => setIsExpanded((value) => !value)}
              className="rounded p-0.5 text-muted-foreground hover:bg-accent"
              aria-label={isExpanded ? '收起节点' : '展开节点'}
            >
              {isExpanded ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
            </button>
          ) : (
            <div className="flex h-5 w-5 items-center justify-center">
              <div className="h-1.5 w-1.5 rounded-full bg-muted-foreground/40" />
            </div>
          )}
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h4 className={cn('break-words font-medium', depth === 0 ? 'text-base text-primary' : 'text-sm')}>
              {node.label}
            </h4>
            {timeRange ? <Badge variant="outline" className="text-[10px]">{timeRange}</Badge> : null}
          </div>
          {node.summary ? (
            <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{node.summary}</p>
          ) : null}
          {refs.length > 0 ? (
            <p className="mt-1 truncate text-[11px] text-muted-foreground">来源：{refs.slice(0, 3).join(', ')}</p>
          ) : null}
        </div>
      </div>

      {hasChildren && isExpanded ? (
        <div className="ml-6 mt-1 flex flex-col gap-1 border-l pl-4">
          {node.children!.map((child) => (
            <MindMapTree key={child.id} node={child} depth={depth + 1} />
          ))}
        </div>
      ) : null}
    </div>
  )
}

export function InteractiveMindMap({ data }: { data: MindMapData }) {
  const mermaid = useMemo(() => toMermaid(data), [data])

  return (
    <div className="flex h-full min-h-0 flex-col rounded-lg border bg-background">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b p-4">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <Network className="h-5 w-5 text-primary" />
            <h3 className="truncate text-lg font-semibold">{data.title || '思维导图'}</h3>
          </div>
          <p className="mt-1 text-xs text-muted-foreground">
            {data.metadata?.totalNodes ?? 0} 个节点，最大深度 {data.metadata?.maxDepth ?? 0}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="outline"
            onClick={() => downloadFile(JSON.stringify(data, null, 2), `${data.title || 'mind-map'}.json`, 'application/json;charset=utf-8')}
          >
            <FileJson className="mr-2 h-4 w-4" />
            JSON
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => downloadFile(mermaid, `${data.title || 'mind-map'}.mmd`, 'text/plain;charset=utf-8')}
          >
            <Download className="mr-2 h-4 w-4" />
            Mermaid
          </Button>
          <Button size="sm" variant="outline" onClick={() => exportPng(data)}>
            <Download className="mr-2 h-4 w-4" />
            PNG
          </Button>
        </div>
      </div>
      <div className="min-h-0 flex-1 overflow-auto p-4">
        <MindMapTree node={data.rootNode} />
      </div>
    </div>
  )
}
