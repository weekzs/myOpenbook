import { useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { QUERY_KEYS } from '@/lib/api/query-client'
import { CreateStudyArtifactRequest, studyApi } from '@/lib/api/study'

export function useCreateStudyArtifact() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (data: CreateStudyArtifactRequest) => studyApi.create(data),
    onSuccess: (artifact, request) => {
      if (artifact.note_id) {
        queryClient.invalidateQueries({
          queryKey: QUERY_KEYS.notes(request.notebook_id),
        })
      }
      toast.success(artifact.note_id ? '已生成并保存到笔记' : '学习材料已生成')
    },
    onError: (error: unknown) => {
      const message = error instanceof Error ? error.message : '生成学习材料失败'
      toast.error(message)
    },
  })
}

