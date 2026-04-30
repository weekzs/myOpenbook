import apiClient from './client'

export interface EdgeVoice {
  id: string
  display_name_zh: string
  locale: string
  gender: string
  region: string
  keywords: string[]
}

export const edgeTtsApi = {
  async listVoices(locale = 'zh'): Promise<EdgeVoice[]> {
    const response = await apiClient.get('/edge-tts/voices', { params: { locale } })
    return response.data
  },

  async preview(voiceId: string, text?: string): Promise<Blob> {
    const response = await apiClient.post(
      '/edge-tts/preview',
      { voice_id: voiceId, text },
      { responseType: 'blob' }
    )
    return response.data
  },
}
