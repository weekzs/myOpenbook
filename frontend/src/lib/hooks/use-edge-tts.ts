import { useMutation, useQuery } from '@tanstack/react-query'
import { edgeTtsApi } from '@/lib/api/edge-tts'

export function useEdgeVoices() {
  return useQuery({
    queryKey: ['edge-tts', 'voices', 'zh'],
    queryFn: () => edgeTtsApi.listVoices('zh'),
    staleTime: 60 * 60 * 1000,
  })
}

export function usePreviewEdgeVoice() {
  return useMutation({
    mutationFn: ({ voiceId, text }: { voiceId: string; text?: string }) =>
      edgeTtsApi.preview(voiceId, text),
  })
}
