import apiClient from './client'

export interface ModelQuickConfigPayload {
  base_url: string
  api_key: string
  model_name: string
  embedding_model_name?: string
  embedding_base_url?: string
  embedding_api_key?: string
  set_as_default: boolean
}

export interface ModelQuickConfigResponse {
  success: boolean
  message: string
  credential_id?: string
  language_model_id?: string
  embedding_model_id?: string
}

export const modelQuickConfigApi = {
  async test(payload: ModelQuickConfigPayload): Promise<ModelQuickConfigResponse> {
    const response = await apiClient.post('/model-quick-config/test', payload)
    return response.data
  },

  async apply(payload: ModelQuickConfigPayload): Promise<ModelQuickConfigResponse> {
    const response = await apiClient.post('/model-quick-config/apply', payload)
    return response.data
  },
}
