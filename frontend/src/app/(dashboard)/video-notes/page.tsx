'use client'

import { useMemo, useState } from 'react'
import Link from 'next/link'
import {
  CheckCircle2,
  Clock3,
  Captions,
  FileVideo,
  Image as ImageIcon,
  Loader2,
  BookOpen,
  Play,
  RefreshCw,
  Sparkles,
  Upload,
  Video,
} from 'lucide-react'
import { toast } from 'sonner'

import { AppShell } from '@/components/layout/AppShell'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Progress } from '@/components/ui/progress'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Separator } from '@/components/ui/separator'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useNotebooks } from '@/lib/hooks/use-notebooks'
import { useCreateVideoNote, useProbeVideo, useVideoNoteJob } from '@/lib/hooks/use-video-notes'
import type { EpisodeScope, VideoProbeEntry, VideoSourceType } from '@/lib/api/video-notes'

export default function VideoNotesPage() {
  const [sourceType, setSourceType] = useState<VideoSourceType>('bilibili')
  const [title, setTitle] = useState('')
  const [url, setUrl] = useState('')
  const [notebookId, setNotebookId] = useState('none')
  const [episodeScope, setEpisodeScope] = useState<EpisodeScope>('current')
  const [selectedEpisodes, setSelectedEpisodes] = useState<number[]>([])
  const [videoFile, setVideoFile] = useState<File | null>(null)
  const [subtitleFile, setSubtitleFile] = useState<File | null>(null)
  const [withImages, setWithImages] = useState(false)
  const [embed, setEmbed] = useState(true)
  const [jobId, setJobId] = useState<string>()

  const { data: notebooks = [] } = useNotebooks(false)
  const probeVideo = useProbeVideo()
  const createVideoNote = useCreateVideoNote()
  const job = useVideoNoteJob(jobId)

  const entries = probeVideo.data?.entries ?? []
  const activeJob = job.data
  const isFinished = activeJob?.status && ['completed', 'failed', 'cancelled'].includes(activeJob.status)
  const canSubmit = useMemo(() => {
    if (createVideoNote.isPending) return false
    if (sourceType === 'bilibili') return url.trim().length > 0
    if (sourceType === 'video') return !!videoFile
    return !!subtitleFile
  }, [createVideoNote.isPending, sourceType, subtitleFile, url, videoFile])

  const submit = async () => {
    try {
      const response = await createVideoNote.mutateAsync({
        sourceType,
        notebookId: notebookId === 'none' ? undefined : notebookId,
        title: title.trim() || undefined,
        url: url.trim() || undefined,
        withImages,
        embed,
        episodeScope,
        episodeIndices: episodeScope === 'custom' ? selectedEpisodes : [],
        videoFile,
        subtitleFile,
      })
      setJobId(response.job_id)
      toast.success('视频笔记任务已提交')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : '视频笔记任务提交失败')
    }
  }

  const runProbe = async () => {
    if (!url.trim()) return
    try {
      const result = await probeVideo.mutateAsync({
        url: url.trim(),
        expandPlaylist: true,
      })
      setSelectedEpisodes(result.entries.slice(0, 1).map((entry) => entry.index))
    } catch (error) {
      toast.error(error instanceof Error ? error.message : '链接探测失败')
    }
  }

  const toggleEpisode = (entry: VideoProbeEntry) => {
    setSelectedEpisodes((current) =>
      current.includes(entry.index)
        ? current.filter((index) => index !== entry.index)
        : [...current, entry.index].sort((a, b) => a - b)
    )
  }

  return (
    <AppShell>
      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 p-6">
          <div className="flex flex-col gap-2">
            <div className="flex items-center gap-3">
              <Video className="h-6 w-6 text-primary" />
              <h1 className="text-2xl font-semibold">视频笔记</h1>
            </div>
            <p className="text-sm text-muted-foreground">
              B站链接、本地视频和字幕文件会进入同一条带时间戳的 Source，并生成结构化笔记。
            </p>
          </div>

          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">输入</CardTitle>
              </CardHeader>
              <CardContent className="space-y-5">
                <Tabs value={sourceType} onValueChange={(value) => setSourceType(value as VideoSourceType)}>
                  <TabsList className="grid w-full grid-cols-3">
                    <TabsTrigger value="bilibili">
                      <Play className="h-4 w-4" />
                      B站
                    </TabsTrigger>
                    <TabsTrigger value="video">
                      <FileVideo className="h-4 w-4" />
                      视频
                    </TabsTrigger>
                    <TabsTrigger value="subtitle">
                      <Captions className="h-4 w-4" />
                      字幕
                    </TabsTrigger>
                  </TabsList>

                  <TabsContent value="bilibili" className="space-y-4 pt-4">
                    <div className="grid gap-2">
                      <Label htmlFor="bili-url">B站链接</Label>
                      <div className="flex gap-2">
                        <Input
                          id="bili-url"
                          value={url}
                          onChange={(event) => setUrl(event.target.value)}
                          placeholder="https://www.bilibili.com/video/BV..."
                        />
                        <Button type="button" variant="outline" onClick={runProbe} disabled={probeVideo.isPending || !url.trim()}>
                          {probeVideo.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
                        </Button>
                      </div>
                    </div>

                    {entries.length > 0 ? (
                      <div className="space-y-3 rounded-md border p-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="text-sm font-medium">
                            {probeVideo.data?.playlist_title || '已探测到视频'}
                          </div>
                          <Select value={episodeScope} onValueChange={(value) => setEpisodeScope(value as EpisodeScope)}>
                            <SelectTrigger className="w-36">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="current">当前视频</SelectItem>
                              <SelectItem value="all">全部分集</SelectItem>
                              <SelectItem value="custom">自选分集</SelectItem>
                            </SelectContent>
                          </Select>
                        </div>
                        {episodeScope === 'custom' ? (
                          <div className="max-h-56 space-y-2 overflow-y-auto pr-1">
                            {entries.map((entry) => (
                              <label key={`${entry.index}-${entry.url}`} className="flex cursor-pointer items-start gap-3 rounded-md px-2 py-2 hover:bg-muted">
                                <Checkbox
                                  checked={selectedEpisodes.includes(entry.index)}
                                  onCheckedChange={() => toggleEpisode(entry)}
                                />
                                <span className="min-w-0 text-sm">
                                  <span className="font-medium">P{entry.index}</span>{' '}
                                  <span className="break-words">{entry.title}</span>
                                </span>
                              </label>
                            ))}
                          </div>
                        ) : (
                          <p className="text-sm text-muted-foreground">
                            {episodeScope === 'all' ? `将处理 ${entries.length} 个分集` : `将处理：${entries[0]?.title}`}
                          </p>
                        )}
                      </div>
                    ) : null}
                  </TabsContent>

                  <TabsContent value="video" className="space-y-4 pt-4">
                    <div className="grid gap-2">
                      <Label htmlFor="video-file">本地视频</Label>
                      <Input
                        id="video-file"
                        type="file"
                        accept="video/*"
                        onChange={(event) => setVideoFile(event.target.files?.[0] ?? null)}
                      />
                    </div>
                  </TabsContent>

                  <TabsContent value="subtitle" className="space-y-4 pt-4">
                    <div className="grid gap-2">
                      <Label htmlFor="subtitle-file">本地字幕</Label>
                      <Input
                        id="subtitle-file"
                        type="file"
                        accept=".srt,.vtt,.txt,.md"
                        onChange={(event) => setSubtitleFile(event.target.files?.[0] ?? null)}
                      />
                    </div>
                    <div className="grid gap-2">
                      <Label htmlFor="subtitle-video-file">配套视频（可选，用于截图）</Label>
                      <Input
                        id="subtitle-video-file"
                        type="file"
                        accept="video/*"
                        onChange={(event) => setVideoFile(event.target.files?.[0] ?? null)}
                      />
                    </div>
                  </TabsContent>
                </Tabs>

                <Separator />

                <div className="grid gap-4 md:grid-cols-2">
                  <div className="grid gap-2">
                    <Label htmlFor="video-title">标题</Label>
                    <Input
                      id="video-title"
                      value={title}
                      onChange={(event) => setTitle(event.target.value)}
                      placeholder="留空时自动使用视频或文件名"
                    />
                  </div>
                  <div className="grid gap-2">
                    <Label>目标 Notebook</Label>
                    <Select value={notebookId} onValueChange={setNotebookId}>
                      <SelectTrigger className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="none">不指定</SelectItem>
                        {notebooks.map((notebook) => (
                          <SelectItem key={notebook.id} value={notebook.id}>
                            {notebook.name}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                </div>

                <div className="grid gap-3 rounded-md border p-3 md:grid-cols-2">
                  <label className="flex items-center gap-3 text-sm">
                    <Checkbox checked={embed} onCheckedChange={(checked) => setEmbed(checked === true)} />
                    <BookOpen className="h-4 w-4 text-muted-foreground" />
                    生成 embedding
                  </label>
                  <label className="flex items-center gap-3 text-sm">
                    <Checkbox checked={withImages} onCheckedChange={(checked) => setWithImages(checked === true)} />
                    <ImageIcon className="h-4 w-4 text-muted-foreground" />
                    生成图文笔记
                  </label>
                </div>

                <div className="flex justify-end">
                  <Button onClick={submit} disabled={!canSubmit}>
                    {createVideoNote.isPending ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Sparkles className="h-4 w-4" />
                    )}
                    生成视频笔记
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <CardTitle className="text-base">任务</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {!activeJob ? (
                  <div className="flex min-h-48 flex-col items-center justify-center gap-3 text-center text-sm text-muted-foreground">
                    <Upload className="h-8 w-8" />
                    <span>提交后会显示任务状态和创建结果。</span>
                  </div>
                ) : (
                  <>
                    <div className="flex items-center justify-between gap-3">
                      <Badge variant={isFinished ? 'secondary' : 'default'} className="gap-1">
                        {isFinished ? <CheckCircle2 className="h-3 w-3" /> : <Clock3 className="h-3 w-3" />}
                        {activeJob.status}
                      </Badge>
                      <Button variant="outline" size="sm" onClick={() => job.refetch()}>
                        <RefreshCw className="h-4 w-4" />
                      </Button>
                    </div>
                    {!isFinished ? <Progress value={45} className="h-2" /> : null}
                    <div className="space-y-2 text-sm">
                      {activeJob.source_ids.map((id) => (
                        <Link key={id} href={`/sources/${encodeURIComponent(id)}`} className="block rounded-md border px-3 py-2 hover:bg-muted">
                          Source: {id}
                        </Link>
                      ))}
                      {activeJob.note_ids.map((id) => (
                        <Link key={id} href={`/notebooks`} className="block rounded-md border px-3 py-2 hover:bg-muted">
                          Note: {id}
                        </Link>
                      ))}
                    </div>
                    {activeJob.errors.length > 0 || activeJob.error_message ? (
                      <Alert variant="destructive">
                        <AlertTitle>任务错误</AlertTitle>
                        <AlertDescription className="space-y-1">
                          {activeJob.error_message ? <div>{activeJob.error_message}</div> : null}
                          {activeJob.errors.map((error) => (
                            <div key={error}>{error}</div>
                          ))}
                        </AlertDescription>
                      </Alert>
                    ) : null}
                  </>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </AppShell>
  )
}
