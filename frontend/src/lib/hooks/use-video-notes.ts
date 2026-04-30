import { useMutation, useQuery } from '@tanstack/react-query'
import { videoNotesApi } from '@/lib/api/video-notes'
import type { CreateVideoNotePayload } from '@/lib/api/video-notes'

export function useProbeVideo() {
  return useMutation({
    mutationFn: ({ url, expandPlaylist }: { url: string; expandPlaylist?: boolean }) =>
      videoNotesApi.probe(url, expandPlaylist),
  })
}

export function useCreateVideoNote() {
  return useMutation({
    mutationFn: (payload: CreateVideoNotePayload) => videoNotesApi.create(payload),
  })
}

export function useVideoNoteJob(jobId?: string) {
  return useQuery({
    queryKey: ['video-notes', 'job', jobId],
    queryFn: () => videoNotesApi.getJob(jobId as string),
    enabled: !!jobId,
    refetchInterval: (query) => {
      const status = query.state.data?.status
      return status && ['completed', 'failed', 'cancelled'].includes(status) ? false : 3000
    },
  })
}
