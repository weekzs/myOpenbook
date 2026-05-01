'use client'

import { useMemo, useState } from 'react'
import {
  AlertCircle,
  BrainCircuit,
  CheckCircle2,
  Clock3,
  FileText,
  Layers3,
  ListChecks,
  Loader2,
  Network,
  RefreshCw,
  Save,
  Sparkles,
} from 'lucide-react'

import {
  AnkiData,
  MindMapData,
  QuizData,
  StudyArtifactResponse,
  StudyArtifactType,
  StudyDifficulty,
} from '@/lib/api/study'
import { useCreateStudyArtifact, useSaveStudyArtifactAsNote, useStudyArtifacts } from '@/lib/hooks/use-study-artifacts'
import type { NoteResponse, SourceListResponse } from '@/lib/types/api'
import { InteractiveFlashcards } from '@/components/study/InteractiveFlashcards'
import { InteractiveMindMap } from '@/components/study/InteractiveMindMap'
import { InteractiveQuiz } from '@/components/study/InteractiveQuiz'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Separator } from '@/components/ui/separator'
import { cn } from '@/lib/utils'

interface StudyPanelProps {
  notebookId: string
  sources: SourceListResponse[]
  notes: NoteResponse[]
}

const artifactOptions: Array<{
  value: StudyArtifactType
  label: string
  description: string
  icon: typeof Network
}> = [
  {
    value: 'mind_map',
    label: '思维导图',
    description: '整理知识结构和章节关系',
    icon: Network,
  },
  {
    value: 'quiz',
    label: '测试题',
    description: '生成单选练习和解析',
    icon: ListChecks,
  },
  {
    value: 'anki',
    label: 'Anki 闪卡',
    description: '站内翻卡复习核心概念',
    icon: Layers3,
  },
]

const difficultyOptions: Array<{ value: StudyDifficulty; label: string }> = [
  { value: 'easy', label: '基础' },
  { value: 'medium', label: '适中' },
  { value: 'hard', label: '进阶' },
]

function artifactIcon(type: StudyArtifactType) {
  if (type === 'mind_map') return Network
  if (type === 'quiz') return ListChecks
  return Layers3
}

function artifactLabel(type: StudyArtifactType) {
  if (type === 'mind_map') return '思维导图'
  if (type === 'quiz') return '测试题'
  return 'Anki 闪卡'
}

function statusLabel(status: StudyArtifactResponse['status']) {
  if (status === 'completed') return '已完成'
  if (status === 'failed') return '生成失败'
  return '生成中'
}

function statusIcon(status: StudyArtifactResponse['status']) {
  if (status === 'completed') return CheckCircle2
  if (status === 'failed') return AlertCircle
  return Clock3
}

function renderArtifact(artifact: StudyArtifactResponse) {
  if (artifact.status === 'generating') {
    const percent = artifact.progress?.percent ?? 35
    return (
      <div className="flex h-full min-h-64 flex-col justify-center gap-4 rounded-lg border border-dashed p-6">
        <div className="flex items-center gap-3">
          <Loader2 className="h-5 w-5 animate-spin text-primary" />
          <div>
            <p className="font-medium">正在生成 {artifactLabel(artifact.artifact_type)}</p>
            <p className="text-sm text-muted-foreground">{artifact.progress?.message || '正在汇总内容并调用模型'}</p>
          </div>
        </div>
        <Progress value={percent} className="h-2" />
      </div>
    )
  }

  if (artifact.status === 'failed') {
    return (
      <Alert variant="destructive">
        <AlertCircle className="h-4 w-4" />
        <AlertTitle>学习材料生成失败</AlertTitle>
        <AlertDescription className="whitespace-pre-wrap">
          {artifact.error_message || '后台任务失败，请查看下方日志。'}
        </AlertDescription>
      </Alert>
    )
  }

  if (artifact.artifact_type === 'mind_map') {
    return <InteractiveMindMap data={artifact.data as MindMapData} />
  }

  if (artifact.artifact_type === 'quiz') {
    return <InteractiveQuiz artifactId={artifact.id} data={artifact.data as QuizData} />
  }

  return <InteractiveFlashcards data={artifact.data as AnkiData} />
}

export function StudyPanel({ notebookId, sources, notes }: StudyPanelProps) {
  const [artifactType, setArtifactType] = useState<StudyArtifactType>('mind_map')
  const [difficulty, setDifficulty] = useState<StudyDifficulty>('medium')
  const [questionCount, setQuestionCount] = useState('10')
  const [selectedArtifactId, setSelectedArtifactId] = useState<string | null>(null)

  const artifactsQuery = useStudyArtifacts(notebookId)
  const createArtifact = useCreateStudyArtifact()
  const saveAsNote = useSaveStudyArtifactAsNote(notebookId)
  const artifacts = useMemo(() => artifactsQuery.data ?? [], [artifactsQuery.data])

  const selectedArtifact = useMemo(() => {
    if (selectedArtifactId) {
      return artifacts.find((artifact) => artifact.id === selectedArtifactId) ?? null
    }
    return artifacts[0] ?? null
  }, [artifacts, selectedArtifactId])

  const hasContent = sources.length > 0 || notes.length > 0
  const selectedOption = artifactOptions.find((option) => option.value === artifactType) ?? artifactOptions[0]
  const SelectedIcon = selectedOption.icon

  const handleGenerate = async () => {
    const response = await createArtifact.mutateAsync({
      notebook_id: notebookId,
      artifact_type: artifactType,
      difficulty,
      question_count: Number(questionCount) || 10,
      language: 'zh-CN',
      include_notes: true,
      source_ids: sources.map((source) => source.id),
    })
    setSelectedArtifactId(response.artifact_id)
  }

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden rounded-lg border bg-background">
      <div className="border-b p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex min-w-0 items-start gap-3">
            <div className="rounded-md bg-primary/10 p-2">
              <BrainCircuit className="h-5 w-5 text-primary" />
            </div>
            <div>
              <h3 className="text-base font-semibold">学习工具</h3>
              <p className="mt-1 text-xs text-muted-foreground">
                在当前笔记本中生成可交互的思维导图、测试题和 Anki 闪卡。
              </p>
            </div>
          </div>
          <Button
            size="sm"
            variant="outline"
            onClick={() => artifactsQuery.refetch()}
            disabled={artifactsQuery.isFetching}
          >
            {artifactsQuery.isFetching ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <RefreshCw className="mr-2 h-4 w-4" />}
            刷新
          </Button>
        </div>
      </div>

      <div className="grid min-h-0 flex-1 gap-0 lg:grid-cols-[320px_minmax(0,1fr)]">
        <aside className="flex min-h-0 flex-col border-b lg:border-b-0 lg:border-r">
          <div className="space-y-4 p-4">
            <div className="grid gap-3">
              <div className="grid gap-2">
                <span className="text-xs font-medium text-muted-foreground">生成类型</span>
                <Select value={artifactType} onValueChange={(value) => setArtifactType(value as StudyArtifactType)}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {artifactOptions.map((option) => (
                      <SelectItem key={option.value} value={option.value}>
                        <div className="flex items-center gap-2">
                          <option.icon className="h-4 w-4" />
                          {option.label}
                        </div>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <p className="text-xs text-muted-foreground">{selectedOption.description}</p>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="grid gap-2">
                  <span className="text-xs font-medium text-muted-foreground">难度</span>
                  <Select value={difficulty} onValueChange={(value) => setDifficulty(value as StudyDifficulty)}>
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {difficultyOptions.map((option) => (
                        <SelectItem key={option.value} value={option.value}>
                          {option.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="grid gap-2">
                  <span className="text-xs font-medium text-muted-foreground">数量</span>
                  <Select value={questionCount} onValueChange={setQuestionCount}>
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="6">6</SelectItem>
                      <SelectItem value="10">10</SelectItem>
                      <SelectItem value="15">15</SelectItem>
                      <SelectItem value="20">20</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <Button onClick={handleGenerate} disabled={createArtifact.isPending || !hasContent}>
                {createArtifact.isPending ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Sparkles className="mr-2 h-4 w-4" />}
                生成{selectedOption.label}
              </Button>
              {!hasContent ? (
                <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
                  当前笔记本还没有可用内容，请先添加来源或笔记。
                </div>
              ) : null}
            </div>
          </div>

          <Separator />

          <div className="min-h-0 flex-1 overflow-y-auto p-4">
            <div className="mb-3 flex items-center justify-between">
              <h4 className="text-sm font-semibold">学习条目</h4>
              <Badge variant="outline">{artifacts.length}</Badge>
            </div>
            {artifactsQuery.isLoading ? (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                正在加载
              </div>
            ) : artifacts.length === 0 ? (
              <div className="rounded-lg border border-dashed p-5 text-center text-sm text-muted-foreground">
                还没有学习条目，先从上方生成一个。
              </div>
            ) : (
              <div className="space-y-2">
                {artifacts.map((artifact) => {
                  const Icon = artifactIcon(artifact.artifact_type)
                  const StatusIcon = statusIcon(artifact.status)
                  const active = selectedArtifact?.id === artifact.id

                  return (
                    <button
                      type="button"
                      key={artifact.id}
                      onClick={() => setSelectedArtifactId(artifact.id)}
                      className={cn(
                        'w-full rounded-md border p-3 text-left transition-colors hover:bg-accent/50',
                        active && 'border-primary bg-primary/5'
                      )}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <Icon className="h-4 w-4 text-primary" />
                            <span className="truncate text-sm font-medium">{artifact.title}</span>
                          </div>
                          <p className="mt-1 text-xs text-muted-foreground">
                            {artifactLabel(artifact.artifact_type)} · {artifact.source_count} 来源 · {artifact.note_count} 笔记
                          </p>
                        </div>
                        <Badge variant={artifact.status === 'failed' ? 'destructive' : 'secondary'} className="shrink-0 gap-1 text-[10px]">
                          <StatusIcon className="h-3 w-3" />
                          {statusLabel(artifact.status)}
                        </Badge>
                      </div>
                    </button>
                  )
                })}
              </div>
            )}
          </div>
        </aside>

        <main className="flex min-h-0 flex-col">
          {selectedArtifact ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3 border-b p-4">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    {(() => {
                      const Icon = artifactIcon(selectedArtifact.artifact_type)
                      return <Icon className="h-5 w-5 text-primary" />
                    })()}
                    <h4 className="truncate text-base font-semibold">{selectedArtifact.title}</h4>
                  </div>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {artifactLabel(selectedArtifact.artifact_type)} · {statusLabel(selectedArtifact.status)}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {selectedArtifact.status === 'completed' && selectedArtifact.markdown ? (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => saveAsNote.mutate(selectedArtifact.id)}
                      disabled={saveAsNote.isPending}
                    >
                      <Save className="mr-2 h-4 w-4" />
                      另存为笔记
                    </Button>
                  ) : null}
                  {selectedArtifact.markdown ? (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        const blob = new Blob([selectedArtifact.markdown || ''], { type: 'text/markdown;charset=utf-8' })
                        const url = URL.createObjectURL(blob)
                        const link = document.createElement('a')
                        link.href = url
                        link.download = `${selectedArtifact.title || 'study-artifact'}.md`
                        link.click()
                        URL.revokeObjectURL(url)
                      }}
                    >
                      <FileText className="mr-2 h-4 w-4" />
                      导出 MD
                    </Button>
                  ) : null}
                </div>
              </div>

              <div className="min-h-0 flex-1 overflow-y-auto p-4">
                {renderArtifact(selectedArtifact)}

                {selectedArtifact.logs?.length ? (
                  <div className="mt-4 rounded-md border bg-muted/20 p-3">
                    <div className="mb-2 text-xs font-medium">生成日志</div>
                    <div className="max-h-44 space-y-2 overflow-y-auto pr-1">
                      {selectedArtifact.logs.slice(-80).map((log, index) => (
                        <div key={`${log.time ?? 'study-log'}-${index}`} className="rounded-sm border bg-background px-2 py-1.5 text-xs">
                          <div className="flex flex-wrap items-center justify-between gap-2 text-muted-foreground">
                            <span>{log.progress != null ? `${log.progress}%` : log.level ?? 'info'}</span>
                            {log.time ? <span>{new Date(log.time).toLocaleTimeString()}</span> : null}
                          </div>
                          <div className={log.level === 'error' ? 'mt-1 text-destructive' : 'mt-1 text-foreground'}>
                            {log.message}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>
            </>
          ) : (
            <div className="flex h-full min-h-64 flex-col items-center justify-center gap-4 p-8 text-center">
              <div className="rounded-full bg-muted p-5">
                <SelectedIcon className="h-8 w-8 text-muted-foreground" />
              </div>
              <div className="max-w-sm">
                <p className="font-medium">选择一种学习工具开始</p>
                <p className="mt-2 text-sm text-muted-foreground">
                  生成后的学习材料会保存在当前笔记本中，并可直接交互使用。
                </p>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  )
}
