import apiClient from './client'

export type StudyArtifactType = 'mind_map' | 'quiz' | 'anki'
export type LegacyStudyArtifactType = StudyArtifactType | 'flashcards'
export type StudyDifficulty = 'easy' | 'medium' | 'hard'
export type StudyArtifactStatus = 'generating' | 'completed' | 'failed'

export interface MindMapNode {
  id: string
  label: string
  summary?: string
  metadata?: {
    level?: number
    chunkIds?: string[]
    keywords?: string[]
    timeRange?: string
    [key: string]: unknown
  }
  children?: MindMapNode[]
}

export interface MindMapData {
  title: string
  rootNode: MindMapNode
  metadata?: {
    totalNodes?: number
    maxDepth?: number
    [key: string]: unknown
  }
}

export interface QuizQuestion {
  id: string
  questionText: string
  options: string[]
  correctAnswer: number
  explanation?: string
  hints?: string[]
  metadata?: {
    chunkIds?: string[]
    timeRange?: string
    [key: string]: unknown
  }
}

export interface QuizData {
  title: string
  questions: QuizQuestion[]
  metadata?: {
    totalQuestions?: number
    [key: string]: unknown
  }
}

export interface AnkiCard {
  id: string
  type: string
  front: string
  back: string
  tags?: string[]
  metadata?: {
    chunkIds?: string[]
    difficulty?: string
    timeRange?: string
    [key: string]: unknown
  }
}

export interface AnkiData {
  title: string
  cards: AnkiCard[]
  metadata?: {
    totalCards?: number
    [key: string]: unknown
  }
}

export type StudyArtifactData = MindMapData | QuizData | AnkiData | Record<string, unknown>

export interface CreateStudyArtifactRequest {
  notebook_id: string
  artifact_type: LegacyStudyArtifactType
  source_ids?: string[]
  difficulty?: StudyDifficulty
  question_count?: number
  language?: string
  include_notes?: boolean
  save_as_note?: boolean
  model_id?: string
}

export interface CreateStudyArtifactResponse {
  artifact_id: string
  job_id: string
  status: StudyArtifactStatus
}

export interface StudyLogEntry {
  time?: string
  message: string
  level?: string
  progress?: number
}

export interface StudyArtifactResponse {
  id: string
  notebook_id: string
  artifact_type: StudyArtifactType
  title: string
  status: StudyArtifactStatus
  data: StudyArtifactData
  markdown?: string | null
  note_id?: string | null
  source_count: number
  note_count: number
  metadata?: Record<string, unknown>
  source_refs?: string[]
  job_id?: string | null
  progress?: {
    percent?: number
    message?: string
    updated?: string
  } | null
  logs?: StudyLogEntry[]
  error_message?: string | null
  created?: string | null
  updated?: string | null
}

export interface StudyArtifactJobStatus {
  job_id: string
  status: string
  artifact_id?: string
  progress?: StudyArtifactResponse['progress']
  logs?: StudyLogEntry[]
  result?: Record<string, unknown>
  error_message?: string | null
}

export interface StudyQuizSessionResponse {
  id: string
  artifact_id: string
  score: number
  total_questions: number
  correct_count: number
  results: Array<{
    question_id: string
    selected?: number | null
    correct_answer: number
    is_correct: boolean
    explanation?: string
  }>
}

export const studyApi = {
  create: async (data: CreateStudyArtifactRequest) => {
    const response = await apiClient.post<CreateStudyArtifactResponse>('/study-artifacts', data)
    return response.data
  },

  listForNotebook: async (notebookId: string) => {
    const response = await apiClient.get<StudyArtifactResponse[]>(
      `/notebooks/${encodeURIComponent(notebookId)}/study-artifacts`
    )
    return response.data
  },

  get: async (artifactId: string) => {
    const response = await apiClient.get<StudyArtifactResponse>(
      `/study-artifacts/${encodeURIComponent(artifactId)}`
    )
    return response.data
  },

  getJob: async (jobId: string) => {
    const response = await apiClient.get<StudyArtifactJobStatus>(
      `/study-artifacts/jobs/${encodeURIComponent(jobId)}`
    )
    return response.data
  },

  saveQuizSession: async (artifactId: string, answers: Record<string, number>) => {
    const response = await apiClient.post<StudyQuizSessionResponse>(
      `/study-artifacts/${encodeURIComponent(artifactId)}/quiz-sessions`,
      { answers }
    )
    return response.data
  },

  saveAsNote: async (artifactId: string) => {
    const response = await apiClient.post<{ note_id: string }>(
      `/study-artifacts/${encodeURIComponent(artifactId)}/save-as-note`
    )
    return response.data
  },

  exportArtifact: async (artifactId: string, format: 'json' | 'markdown' | 'mermaid') => {
    const response = await apiClient.get(
      `/study-artifacts/${encodeURIComponent(artifactId)}/export`,
      { params: { format }, responseType: 'text' }
    )
    return response.data as string
  },
}
