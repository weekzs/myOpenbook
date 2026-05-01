import apiClient from './client'
import { getApiUrl } from '@/lib/config'
import {
  PodcastEpisode,
  EpisodeProfile,
  SpeakerProfile,
  Language,
  PodcastGenerationRequest,
  PodcastGenerationResponse,
  EpisodeStatus,
} from '@/lib/types/podcasts'

export type EpisodeProfileInput = Omit<EpisodeProfile, 'id'>
export type SpeakerProfileInput = Omit<SpeakerProfile, 'id'>

export interface PodcastJobStatus {
  job_id: string
  status: EpisodeStatus
  progress?: PodcastEpisode['progress']
  logs?: PodcastEpisode['logs']
  error_message?: string | null
  result?: {
    episode_id?: string
    [key: string]: unknown
  } | null
}

export interface PendingPodcastJob {
  job_id: string
  episode_name: string
  episode_profile: string
  speaker_profile: string
  created: string
}

const PENDING_PODCAST_JOBS_KEY = 'lingyi-pending-podcast-jobs:v1'
const PENDING_JOB_MAX_AGE_MS = 3 * 24 * 60 * 60 * 1000

function canUseLocalStorage() {
  return typeof window !== 'undefined' && Boolean(window.localStorage)
}

function safeParsePendingJobs(raw: string | null): PendingPodcastJob[] {
  if (!raw) {
    return []
  }

  try {
    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed)) {
      return []
    }
    return parsed.filter((item): item is PendingPodcastJob =>
      item &&
      typeof item.job_id === 'string' &&
      typeof item.episode_name === 'string' &&
      typeof item.episode_profile === 'string' &&
      typeof item.speaker_profile === 'string' &&
      typeof item.created === 'string'
    )
  } catch {
    return []
  }
}

export function readPendingPodcastJobs(): PendingPodcastJob[] {
  if (!canUseLocalStorage()) {
    return []
  }

  const now = Date.now()
  const jobs = safeParsePendingJobs(window.localStorage.getItem(PENDING_PODCAST_JOBS_KEY))
    .filter((job) => {
      const created = Date.parse(job.created)
      return Number.isFinite(created) && now - created < PENDING_JOB_MAX_AGE_MS
    })

  writePendingPodcastJobs(jobs)
  return jobs
}

export function writePendingPodcastJobs(jobs: PendingPodcastJob[]) {
  if (!canUseLocalStorage()) {
    return
  }

  window.localStorage.setItem(PENDING_PODCAST_JOBS_KEY, JSON.stringify(jobs.slice(0, 20)))
}

export function addPendingPodcastJob(job: PendingPodcastJob) {
  const jobs = readPendingPodcastJobs().filter((item) => item.job_id !== job.job_id)
  writePendingPodcastJobs([job, ...jobs])
}

export function removePendingPodcastJob(jobId: string) {
  const jobs = readPendingPodcastJobs().filter((item) => item.job_id !== jobId)
  writePendingPodcastJobs(jobs)
}

function normalizeEpisodeStatus(status?: string | null): EpisodeStatus {
  if (
    status === 'running' ||
    status === 'processing' ||
    status === 'completed' ||
    status === 'failed' ||
    status === 'error' ||
    status === 'pending' ||
    status === 'submitted'
  ) {
    return status
  }
  return 'pending'
}

function sameRecordId(left?: string | null, right?: string | null) {
  if (!left || !right) {
    return false
  }
  const leftTail = left.includes(':') ? left.split(':').pop() : left
  const rightTail = right.includes(':') ? right.split(':').pop() : right
  return left === right || leftTail === rightTail
}

async function fetchPodcastJobStatus(jobId: string): Promise<PodcastJobStatus> {
  const response = await apiClient.get<PodcastJobStatus>(
    `/podcasts/jobs/${encodeURIComponent(jobId)}`
  )
  return response.data
}

async function mergePendingPodcastJobs(serverEpisodes: PodcastEpisode[]) {
  const pendingJobs = readPendingPodcastJobs()
  if (pendingJobs.length === 0) {
    return serverEpisodes
  }

  const statuses = await Promise.all(
    pendingJobs.map(async (job) => {
      try {
        return {
          job,
          status: await fetchPodcastJobStatus(job.job_id),
          error: null as string | null,
        }
      } catch (error) {
        return {
          job,
          status: null,
          error: error instanceof Error ? error.message : '暂时无法读取任务状态',
        }
      }
    })
  )

  const virtualEpisodes: PodcastEpisode[] = []
  const completedJobIds = new Set<string>()

  for (const item of statuses) {
    const { job, status } = item
    const resultEpisodeId = status?.result?.episode_id
    const hasServerEpisode = serverEpisodes.some((episode) => sameRecordId(episode.id, resultEpisodeId))

    if (hasServerEpisode) {
      completedJobIds.add(job.job_id)
      continue
    }

    virtualEpisodes.push({
      id: `pending:${job.job_id}`,
      name: job.episode_name,
      episode_profile: {
        id: `pending-episode-profile:${job.job_id}`,
        name: job.episode_profile,
        description: '',
        speaker_config: job.speaker_profile,
        default_briefing: '',
        num_segments: 0,
      },
      speaker_profile: {
        id: `pending-speaker-profile:${job.job_id}`,
        name: job.speaker_profile,
        description: '',
        speakers: [],
      },
      briefing: '',
      created: job.created,
      job_status: normalizeEpisodeStatus(status?.status),
      progress: status?.progress ?? { percent: 5, message: '正在等待任务状态' },
      logs: status?.logs ?? [],
      error_message: status?.error_message ?? item.error,
    })
  }

  if (completedJobIds.size > 0) {
    writePendingPodcastJobs(
      pendingJobs.filter((job) => !completedJobIds.has(job.job_id))
    )
  }

  return [...virtualEpisodes, ...serverEpisodes]
}

export async function resolvePodcastAssetUrl(path?: string | null): Promise<string | undefined> {
  if (!path) {
    return undefined
  }

  if (/^https?:\/\//i.test(path)) {
    return path
  }

  const base = await getApiUrl()

  if (path.startsWith('/')) {
    return `${base}${path}`
  }

  return `${base}/${path}`
}

export const podcastsApi = {
  listEpisodes: async () => {
    const response = await apiClient.get<PodcastEpisode[]>('/podcasts/episodes')
    return mergePendingPodcastJobs(response.data)
  },

  deleteEpisode: async (episodeId: string) => {
    if (episodeId.startsWith('pending:')) {
      removePendingPodcastJob(episodeId.replace(/^pending:/, ''))
      return
    }
    await apiClient.delete(`/podcasts/episodes/${episodeId}`)
  },

  retryEpisode: async (episodeId: string) => {
    const response = await apiClient.post<{ job_id: string; message: string }>(
      `/podcasts/episodes/${episodeId}/retry`
    )
    return response.data
  },

  listEpisodeProfiles: async () => {
    const response = await apiClient.get<EpisodeProfile[]>('/episode-profiles')
    return response.data
  },

  createEpisodeProfile: async (payload: EpisodeProfileInput) => {
    const response = await apiClient.post<EpisodeProfile>(
      '/episode-profiles',
      payload
    )
    return response.data
  },

  updateEpisodeProfile: async (profileId: string, payload: EpisodeProfileInput) => {
    const response = await apiClient.put<EpisodeProfile>(
      `/episode-profiles/${profileId}`,
      payload
    )
    return response.data
  },

  deleteEpisodeProfile: async (profileId: string) => {
    await apiClient.delete(`/episode-profiles/${profileId}`)
  },

  duplicateEpisodeProfile: async (profileId: string) => {
    const response = await apiClient.post<EpisodeProfile>(
      `/episode-profiles/${profileId}/duplicate`
    )
    return response.data
  },

  listSpeakerProfiles: async () => {
    const response = await apiClient.get<SpeakerProfile[]>('/speaker-profiles')
    return response.data
  },

  createSpeakerProfile: async (payload: SpeakerProfileInput) => {
    const response = await apiClient.post<SpeakerProfile>(
      '/speaker-profiles',
      payload
    )
    return response.data
  },

  updateSpeakerProfile: async (profileId: string, payload: SpeakerProfileInput) => {
    const response = await apiClient.put<SpeakerProfile>(
      `/speaker-profiles/${profileId}`,
      payload
    )
    return response.data
  },

  deleteSpeakerProfile: async (profileId: string) => {
    await apiClient.delete(`/speaker-profiles/${profileId}`)
  },

  duplicateSpeakerProfile: async (profileId: string) => {
    const response = await apiClient.post<SpeakerProfile>(
      `/speaker-profiles/${profileId}/duplicate`
    )
    return response.data
  },

  generatePodcast: async (payload: PodcastGenerationRequest) => {
    const response = await apiClient.post<PodcastGenerationResponse>(
      '/podcasts/generate',
      payload
    )
    addPendingPodcastJob({
      job_id: response.data.job_id,
      episode_name: response.data.episode_name || payload.episode_name,
      episode_profile: response.data.episode_profile || payload.episode_profile,
      speaker_profile: payload.speaker_profile,
      created: new Date().toISOString(),
    })
    return response.data
  },

  getJobStatus: async (jobId: string) => {
    return fetchPodcastJobStatus(jobId)
  },

  listLanguages: async () => {
    const response = await apiClient.get<Language[]>('/languages')
    return response.data
  },
}
