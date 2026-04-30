'use client'

import { useEffect, useMemo, useState } from 'react'
import {
  BookOpen,
  BrainCircuit,
  CheckCircle2,
  FileQuestion,
  Layers3,
  ListChecks,
  Loader2,
  Network,
  RefreshCw,
  Save,
  Sparkles,
} from 'lucide-react'

import { AppShell } from '@/components/layout/AppShell'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Separator } from '@/components/ui/separator'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Textarea } from '@/components/ui/textarea'
import {
  Flashcard,
  MindMapNode,
  QuizQuestion,
  StudyArtifactResponse,
  StudyArtifactType,
  StudyDifficulty,
} from '@/lib/api/study'
import { useNotebooks } from '@/lib/hooks/use-notebooks'
import { useSources } from '@/lib/hooks/use-sources'
import { useCreateStudyArtifact } from '@/lib/hooks/use-study-artifacts'
import { cn } from '@/lib/utils'

const artifactOptions: Array<{
  value: StudyArtifactType
  label: string
  icon: typeof Network
}> = [
  { value: 'mind_map', label: '思维导图', icon: Network },
  { value: 'quiz', label: '测试题', icon: ListChecks },
  { value: 'flashcards', label: '闪卡', icon: Layers3 },
]

const difficultyLabels: Record<StudyDifficulty, string> = {
  easy: '基础',
  medium: '适中',
  hard: '进阶',
}

function getArtifactIcon(type: StudyArtifactType) {
  return artifactOptions.find((option) => option.value === type)?.icon ?? BrainCircuit
}

function getArtifactLabel(type: StudyArtifactType) {
  return artifactOptions.find((option) => option.value === type)?.label ?? '学习材料'
}

function refsLabel(item: { source_refs?: string[]; time_range?: string }) {
  const pieces = []
  if (item.source_refs?.length) pieces.push(item.source_refs.slice(0, 2).join(', '))
  if (item.time_range) pieces.push(item.time_range)
  return pieces.join(' · ')
}

function MindMapPreview({ node, depth = 0 }: { node: MindMapNode; depth?: number }) {
  const children = Array.isArray(node.children) ? node.children : []

  return (
    <div className={cn('flex items-start gap-4', depth > 0 && 'pl-2')}>
      <div
        className={cn(
          'w-56 shrink-0 rounded-md border bg-background p-3 shadow-sm',
          depth === 0 && 'border-primary/40 bg-primary/5'
        )}
      >
        <div className="text-sm font-semibold leading-snug">{node.title || '未命名节点'}</div>
        {node.summary ? (
          <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{node.summary}</p>
        ) : null}
        {refsLabel(node) ? (
          <div className="mt-3 text-[11px] leading-relaxed text-muted-foreground">
            {refsLabel(node)}
          </div>
        ) : null}
      </div>
      {children.length > 0 ? (
        <div className="grid gap-3 border-l pl-4">
          {children.map((child, index) => (
            <MindMapPreview key={`${child.title}-${index}-${depth}`} node={child} depth={depth + 1} />
          ))}
        </div>
      ) : null}
    </div>
  )
}

function QuizPreview({ questions }: { questions: QuizQuestion[] }) {
  if (!questions.length) {
    return <EmptyPreview label="还没有生成测试题" />
  }

  return (
    <div className="space-y-4">
      {questions.map((question, index) => (
        <div key={`${question.question}-${index}`} className="rounded-md border p-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="secondary">第 {index + 1} 题</Badge>
            <Badge variant="outline">{question.type || 'question'}</Badge>
            {question.difficulty ? <Badge variant="outline">{question.difficulty}</Badge> : null}
          </div>
          <h3 className="mt-3 text-base font-semibold leading-relaxed">{question.question}</h3>
          {question.options?.length ? (
            <div className="mt-3 grid gap-2">
              {question.options.map((option, optionIndex) => (
                <div key={`${option}-${optionIndex}`} className="rounded-md bg-muted/50 px-3 py-2 text-sm">
                  {String.fromCharCode(65 + optionIndex)}. {option}
                </div>
              ))}
            </div>
          ) : null}
          <Separator className="my-3" />
          <div className="space-y-2 text-sm">
            <div>
              <span className="font-medium">答案：</span>
              {question.answer}
            </div>
            {question.explanation ? (
              <div className="text-muted-foreground">
                <span className="font-medium text-foreground">解析：</span>
                {question.explanation}
              </div>
            ) : null}
            {refsLabel(question) ? (
              <div className="text-xs text-muted-foreground">{refsLabel(question)}</div>
            ) : null}
          </div>
        </div>
      ))}
    </div>
  )
}

function FlashcardsPreview({ cards }: { cards: Flashcard[] }) {
  const [revealed, setRevealed] = useState<Record<number, boolean>>({})

  if (!cards.length) {
    return <EmptyPreview label="还没有生成闪卡" />
  }

  return (
    <div className="grid gap-4 md:grid-cols-2">
      {cards.map((card, index) => {
        const isRevealed = revealed[index] === true
        return (
          <div key={`${card.front}-${index}`} className="flex min-h-56 flex-col rounded-md border bg-background p-4">
            <div className="flex items-center justify-between gap-2">
              <Badge variant="secondary">卡片 {index + 1}</Badge>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() =>
                  setRevealed((current) => ({
                    ...current,
                    [index]: !isRevealed,
                  }))
                }
              >
                {isRevealed ? '隐藏答案' : '显示答案'}
              </Button>
            </div>
            <div className="mt-4 flex-1">
              <div className="text-xs font-medium text-muted-foreground">正面</div>
              <div className="mt-2 text-base font-semibold leading-relaxed">{card.front}</div>
              {isRevealed ? (
                <div className="mt-5 rounded-md bg-muted/60 p-3">
                  <div className="text-xs font-medium text-muted-foreground">背面</div>
                  <div className="mt-2 text-sm leading-relaxed">{card.back}</div>
                </div>
              ) : null}
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {card.tags?.map((tag) => (
                <Badge key={tag} variant="outline">{tag}</Badge>
              ))}
            </div>
            {refsLabel(card) ? (
              <div className="mt-3 text-xs text-muted-foreground">{refsLabel(card)}</div>
            ) : null}
          </div>
        )
      })}
    </div>
  )
}

function EmptyPreview({ label }: { label: string }) {
  return (
    <div className="flex min-h-72 flex-col items-center justify-center gap-3 rounded-md border border-dashed text-center text-sm text-muted-foreground">
      <BrainCircuit className="h-9 w-9" />
      <span>{label}</span>
    </div>
  )
}

function ArtifactPreview({ artifact }: { artifact?: StudyArtifactResponse }) {
  if (!artifact) {
    return <EmptyPreview label="选择 Notebook 后生成学习材料" />
  }

  if (artifact.artifact_type === 'mind_map') {
    return (
      <ScrollArea className="h-[620px] rounded-md border bg-muted/20 p-4">
        <div className="min-w-[720px] p-2">
          <MindMapPreview node={artifact.data as MindMapNode} />
        </div>
      </ScrollArea>
    )
  }

  if (artifact.artifact_type === 'quiz') {
    const data = artifact.data as { questions: QuizQuestion[] }
    return <QuizPreview questions={data.questions ?? []} />
  }

  const data = artifact.data as { cards: Flashcard[] }
  return <FlashcardsPreview cards={data.cards ?? []} />
}

export default function StudyPage() {
  const [notebookId, setNotebookId] = useState('')
  const [artifactType, setArtifactType] = useState<StudyArtifactType>('mind_map')
  const [difficulty, setDifficulty] = useState<StudyDifficulty>('medium')
  const [questionCount, setQuestionCount] = useState(10)
  const [selectedSourceIds, setSelectedSourceIds] = useState<string[]>([])
  const [includeNotes, setIncludeNotes] = useState(true)
  const [saveAsNote, setSaveAsNote] = useState(true)
  const [artifact, setArtifact] = useState<StudyArtifactResponse>()

  const { data: notebooks = [] } = useNotebooks(false)
  const { data: sources = [], isLoading: sourcesLoading } = useSources(notebookId)
  const createArtifact = useCreateStudyArtifact()

  useEffect(() => {
    if (!notebookId && notebooks.length > 0) {
      setNotebookId(notebooks[0].id)
    }
  }, [notebookId, notebooks])

  useEffect(() => {
    setSelectedSourceIds([])
    setArtifact(undefined)
  }, [notebookId])

  const selectedNotebook = useMemo(
    () => notebooks.find((notebook) => notebook.id === notebookId),
    [notebookId, notebooks]
  )

  const canGenerate = !!notebookId && !createArtifact.isPending
  const ArtifactIcon = getArtifactIcon(artifactType)

  const toggleSource = (sourceId: string) => {
    setSelectedSourceIds((current) =>
      current.includes(sourceId)
        ? current.filter((id) => id !== sourceId)
        : [...current, sourceId]
    )
  }

  const generate = async () => {
    if (!notebookId) return
    const response = await createArtifact.mutateAsync({
      notebook_id: notebookId,
      artifact_type: artifactType,
      source_ids: selectedSourceIds.length > 0 ? selectedSourceIds : undefined,
      difficulty,
      question_count: questionCount,
      language: 'zh-CN',
      include_notes: includeNotes,
      save_as_note: saveAsNote,
    })
    setArtifact(response)
  }

  return (
    <AppShell>
      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto flex w-full max-w-7xl flex-col gap-6 p-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <BrainCircuit className="h-6 w-6 text-primary" />
              <div>
                <h1 className="text-2xl font-semibold">学习工具</h1>
                <div className="mt-1 flex flex-wrap gap-2">
                  <Badge variant="secondary">思维导图</Badge>
                  <Badge variant="secondary">测试题</Badge>
                  <Badge variant="secondary">闪卡</Badge>
                </div>
              </div>
            </div>
            {artifact?.note_id ? (
              <Badge variant="outline" className="gap-1">
                <CheckCircle2 className="h-3 w-3" />
                已保存为笔记
              </Badge>
            ) : null}
          </div>

          <div className="grid gap-6 xl:grid-cols-[360px_minmax(0,1fr)]">
            <Card className="h-fit">
              <CardHeader className="pb-3">
                <CardTitle className="flex items-center gap-2 text-base">
                  <ArtifactIcon className="h-4 w-4" />
                  生成设置
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-5">
                <div className="grid gap-2">
                  <Label>Notebook</Label>
                  <Select value={notebookId} onValueChange={setNotebookId}>
                    <SelectTrigger className="w-full">
                      <SelectValue placeholder="选择 Notebook" />
                    </SelectTrigger>
                    <SelectContent>
                      {notebooks.map((notebook) => (
                        <SelectItem key={notebook.id} value={notebook.id}>
                          {notebook.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  {selectedNotebook ? (
                    <div className="text-xs text-muted-foreground">
                      {selectedNotebook.source_count} 个来源 · {selectedNotebook.note_count} 个笔记
                    </div>
                  ) : null}
                </div>

                <div className="grid gap-2">
                  <Label>类型</Label>
                  <Tabs value={artifactType} onValueChange={(value) => setArtifactType(value as StudyArtifactType)}>
                    <TabsList className="grid w-full grid-cols-3">
                      {artifactOptions.map((option) => (
                        <TabsTrigger key={option.value} value={option.value}>
                          <option.icon className="h-4 w-4" />
                          {option.label}
                        </TabsTrigger>
                      ))}
                    </TabsList>
                  </Tabs>
                </div>

                <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-1">
                  <div className="grid gap-2">
                    <Label>难度</Label>
                    <Select value={difficulty} onValueChange={(value) => setDifficulty(value as StudyDifficulty)}>
                      <SelectTrigger className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {Object.entries(difficultyLabels).map(([value, label]) => (
                          <SelectItem key={value} value={value}>
                            {label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="grid gap-2">
                    <Label htmlFor="question-count">
                      {artifactType === 'flashcards' ? '卡片数量' : '题目数量'}
                    </Label>
                    <Input
                      id="question-count"
                      type="number"
                      min={1}
                      max={50}
                      value={questionCount}
                      disabled={artifactType === 'mind_map'}
                      onChange={(event) => setQuestionCount(Number(event.target.value))}
                    />
                  </div>
                </div>

                <div className="grid gap-3 rounded-md border p-3">
                  <label className="flex items-center gap-3 text-sm">
                    <Checkbox checked={includeNotes} onCheckedChange={(checked) => setIncludeNotes(checked === true)} />
                    <BookOpen className="h-4 w-4 text-muted-foreground" />
                    包含已有笔记
                  </label>
                  <label className="flex items-center gap-3 text-sm">
                    <Checkbox checked={saveAsNote} onCheckedChange={(checked) => setSaveAsNote(checked === true)} />
                    <Save className="h-4 w-4 text-muted-foreground" />
                    生成后保存为笔记
                  </label>
                </div>

                <Separator />

                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-3">
                    <Label>来源范围</Label>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      onClick={() => setSelectedSourceIds([])}
                      disabled={selectedSourceIds.length === 0}
                    >
                      全部
                    </Button>
                  </div>
                  <ScrollArea className="h-56 rounded-md border">
                    <div className="space-y-1 p-2">
                      {sourcesLoading ? (
                        <div className="flex h-28 items-center justify-center text-sm text-muted-foreground">
                          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                          加载来源
                        </div>
                      ) : sources.length > 0 ? (
                        sources.map((source) => (
                          <label
                            key={source.id}
                            className="flex cursor-pointer items-start gap-3 rounded-md px-2 py-2 hover:bg-muted"
                          >
                            <Checkbox
                              checked={selectedSourceIds.includes(source.id)}
                              onCheckedChange={() => toggleSource(source.id)}
                            />
                            <span className="min-w-0 text-sm">
                              <span className="block truncate font-medium">
                                {source.title || source.id}
                              </span>
                              <span className="text-xs text-muted-foreground">
                                {source.embedded ? '已 embedding' : '未 embedding'}
                              </span>
                            </span>
                          </label>
                        ))
                      ) : (
                        <div className="flex h-28 items-center justify-center text-sm text-muted-foreground">
                          当前 Notebook 没有来源
                        </div>
                      )}
                    </div>
                  </ScrollArea>
                  <div className="text-xs text-muted-foreground">
                    {selectedSourceIds.length > 0 ? `已选择 ${selectedSourceIds.length} 个来源` : '未选择时使用全部来源'}
                  </div>
                </div>

                <Button className="w-full" onClick={generate} disabled={!canGenerate}>
                  {createArtifact.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Sparkles className="h-4 w-4" />
                  )}
                  生成{getArtifactLabel(artifactType)}
                </Button>
              </CardContent>
            </Card>

            <div className="min-w-0 space-y-6">
              {createArtifact.error ? (
                <Alert variant="destructive">
                  <FileQuestion className="h-4 w-4" />
                  <AlertTitle>生成失败</AlertTitle>
                  <AlertDescription>
                    {createArtifact.error instanceof Error ? createArtifact.error.message : '请检查模型配置和 Notebook 内容'}
                  </AlertDescription>
                </Alert>
              ) : null}

              <Card>
                <CardHeader className="pb-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <CardTitle className="flex items-center gap-2 text-base">
                      <ArtifactIcon className="h-4 w-4" />
                      {artifact?.title || getArtifactLabel(artifactType)}
                    </CardTitle>
                    {artifact ? (
                      <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
                        <Badge variant="outline">{artifact.source_count} 来源</Badge>
                        <Badge variant="outline">{artifact.note_count} 笔记</Badge>
                      </div>
                    ) : null}
                  </div>
                </CardHeader>
                <CardContent>
                  <Tabs defaultValue="preview">
                    <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                      <TabsList>
                        <TabsTrigger value="preview">
                          <BrainCircuit className="h-4 w-4" />
                          预览
                        </TabsTrigger>
                        <TabsTrigger value="markdown" disabled={!artifact}>
                          <FileQuestion className="h-4 w-4" />
                          Markdown
                        </TabsTrigger>
                      </TabsList>
                      {artifact ? (
                        <Button type="button" variant="outline" size="sm" onClick={generate} disabled={!canGenerate}>
                          <RefreshCw className="h-4 w-4" />
                          重新生成
                        </Button>
                      ) : null}
                    </div>
                    <TabsContent value="preview">
                      <ArtifactPreview artifact={artifact} />
                    </TabsContent>
                    <TabsContent value="markdown">
                      <Textarea
                        value={artifact?.markdown ?? ''}
                        readOnly
                        className="min-h-[620px] resize-none font-mono text-sm"
                      />
                    </TabsContent>
                  </Tabs>
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  )
}

