import apiClient from './client'

export type VideoSourceType = 'bilibili' | 'video' | 'subtitle'
export type EpisodeScope = 'current' | 'all' | 'custom'

export interface VideoProbeEntry {
  index: number
  title: string
  duration?: number
  url: string
}

export interface VideoProbeResponse {
  is_playlist: boolean
  playlist_title: string
  entries: VideoProbeEntry[]
  total: number
}

export interface CreateVideoNotePayload {
  sourceType: VideoSourceType
  notebookId?: string
  title?: string
  url?: string
  withImages: boolean
  embed: boolean
  episodeScope: EpisodeScope
  episodeIndices: number[]
  videoFile?: File | null
  subtitleFile?: File | null
}

export interface VideoNoteJobResponse {
  job_id: string
  request_id: string
  status: string
}

export interface VideoNoteJobStatus {
  job_id: string
  status: string
  request_id?: string
  source_ids: string[]
  note_ids: string[]
  errors: string[]
  result?: Record<string, unknown>
  error_message?: string
}

export const videoNotesApi = {
  async probe(url: string, expandPlaylist = true): Promise<VideoProbeResponse> {
    const response = await apiClient.post('/video-notes/probe', {
      url,
      expand_playlist: expandPlaylist,
    })
    return response.data
  },

  async create(payload: CreateVideoNotePayload): Promise<VideoNoteJobResponse> {
    const formData = new FormData()
    formData.append('source_type', payload.sourceType)
    formData.append('with_images', String(payload.withImages))
    formData.append('embed', String(payload.embed))
    formData.append('episode_scope', payload.episodeScope)
    if (payload.notebookId) formData.append('notebook_id', payload.notebookId)
    if (payload.title) formData.append('title', payload.title)
    if (payload.url) formData.append('url', payload.url)
    if (payload.episodeIndices.length > 0) {
      formData.append('episode_indices', JSON.stringify(payload.episodeIndices))
    }
    if (payload.videoFile) formData.append('video_file', payload.videoFile)
    if (payload.subtitleFile) formData.append('subtitle_file', payload.subtitleFile)

    const response = await apiClient.post('/video-notes', formData)
    return response.data
  },

  async getJob(jobId: string): Promise<VideoNoteJobStatus> {
    const response = await apiClient.get(`/video-notes/jobs/${encodeURIComponent(jobId)}`)
    return response.data
  },
}
