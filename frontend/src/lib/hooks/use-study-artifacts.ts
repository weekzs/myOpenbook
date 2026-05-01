import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { QUERY_KEYS } from '@/lib/api/query-client'
import { CreateStudyArtifactRequest, studyApi } from '@/lib/api/study'

export function useStudyArtifacts(notebookId: string) {
  return useQuery({
    queryKey: QUERY_KEYS.studyArtifacts(notebookId),
    queryFn: () => studyApi.listForNotebook(notebookId),
    enabled: !!notebookId,
    refetchInterval: (query) => {
      const artifacts = query.state.data ?? []
      return artifacts.some((artifact) => artifact.status === 'generating') ? 3000 : false
    },
  })
}

export function useStudyArtifact(artifactId?: string) {
  return useQuery({
    queryKey: artifactId ? QUERY_KEYS.studyArtifact(artifactId) : ['study-artifacts', 'empty'],
    queryFn: () => studyApi.get(artifactId as string),
    enabled: !!artifactId,
    refetchInterval: (query) => {
      const artifact = query.state.data
      return artifact?.status === 'generating' ? 3000 : false
    },
  })
}

export function useStudyArtifactJob(jobId?: string) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.studyArtifactJob(jobId) : ['study-artifacts', 'job', 'empty'],
    queryFn: () => studyApi.getJob(jobId as string),
    enabled: !!jobId,
    refetchInterval: (query) => {
      const status = query.state.data?.status
      return status && ['completed', 'failed', 'cancelled', 'error'].includes(status)
        ? false
        : 3000
    },
  })
}

export function useCreateStudyArtifact() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: CreateStudyArtifactRequest) => studyApi.create(data),
    onSuccess: (response, request) => {
      queryClient.invalidateQueries({
        queryKey: QUERY_KEYS.studyArtifacts(request.notebook_id),
      })
      toast.success('学习材料已开始生成')
      return response
    },
    onError: (error: unknown) => {
      const message = error instanceof Error ? error.message : '生成学习材料失败'
      toast.error(message)
    },
  })
}

export function useSaveQuizSession(artifactId: string) {
  return useMutation({
    mutationFn: (answers: Record<string, number>) =>
      studyApi.saveQuizSession(artifactId, answers),
  })
}

export function useSaveStudyArtifactAsNote(notebookId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (artifactId: string) => studyApi.saveAsNote(artifactId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.notes(notebookId) })
      toast.success('已另存为笔记')
    },
    onError: (error: unknown) => {
      toast.error(error instanceof Error ? error.message : '另存为笔记失败')
    },
  })
}
