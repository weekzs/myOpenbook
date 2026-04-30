import { useMutation, useQueryClient } from '@tanstack/react-query'
import { modelQuickConfigApi } from '@/lib/api/model-quick-config'
import type { ModelQuickConfigPayload } from '@/lib/api/model-quick-config'

export function useTestModelQuickConfig() {
  return useMutation({
    mutationFn: (payload: ModelQuickConfigPayload) => modelQuickConfigApi.test(payload),
  })
}

export function useApplyModelQuickConfig() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: ModelQuickConfigPayload) => modelQuickConfigApi.apply(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['models'] })
      queryClient.invalidateQueries({ queryKey: ['credentials'] })
    },
  })
}
