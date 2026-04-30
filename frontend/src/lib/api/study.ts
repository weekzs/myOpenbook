import apiClient from './client'

export type StudyArtifactType = 'mind_map' | 'quiz' | 'flashcards'
export type StudyDifficulty = 'easy' | 'medium' | 'hard'

export interface MindMapNode {
  title: string
  summary?: string
  source_refs?: string[]
  time_range?: string
  children?: MindMapNode[]
}

export interface QuizQuestion {
  type: string
  question: string
  options?: string[]
  answer: string
  explanation?: string
  difficulty?: StudyDifficulty | string
  source_refs?: string[]
  time_range?: string
}

export interface Flashcard {
  front: string
  back: string
  tags?: string[]
  source_refs?: string[]
  time_range?: string
}

export type StudyArtifactData =
  | MindMapNode
  | { title: string; questions: QuizQuestion[] }
  | { title: string; cards: Flashcard[] }

export interface CreateStudyArtifactRequest {
  notebook_id: string
  artifact_type: StudyArtifactType
  source_ids?: string[]
  difficulty?: StudyDifficulty
  question_count?: number
  language?: string
  include_notes?: boolean
  save_as_note?: boolean
  model_id?: string
}

export interface StudyArtifactResponse {
  artifact_type: StudyArtifactType
  title: string
  data: StudyArtifactData
  markdown: string
  note_id?: string | null
  source_count: number
  note_count: number
}

export const studyApi = {
  create: async (data: CreateStudyArtifactRequest) => {
    const response = await apiClient.post<StudyArtifactResponse>('/study-artifacts', data)
    return response.data
  },
}

