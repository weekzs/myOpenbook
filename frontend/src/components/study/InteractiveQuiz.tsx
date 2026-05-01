'use client'

import { useMemo, useState } from 'react'
import { CheckCircle2, HelpCircle, Lightbulb, ListChecks, RotateCcw, XCircle } from 'lucide-react'

import { QuizData } from '@/lib/api/study'
import { useSaveQuizSession } from '@/lib/hooks/use-study-artifacts'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Label } from '@/components/ui/label'
import { Progress } from '@/components/ui/progress'
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group'
import { cn } from '@/lib/utils'

export function InteractiveQuiz({
  artifactId,
  data,
}: {
  artifactId: string
  data: QuizData
}) {
  const [answers, setAnswers] = useState<Record<string, number>>({})
  const [submitted, setSubmitted] = useState(false)
  const [showHints, setShowHints] = useState<Record<string, boolean>>({})
  const saveSession = useSaveQuizSession(artifactId)
  const questions = useMemo(() => data.questions ?? [], [data.questions])

  const score = useMemo(() => {
    return questions.reduce((total, question) => {
      return total + (answers[question.id] === question.correctAnswer ? 1 : 0)
    }, 0)
  }, [answers, questions])

  const answeredCount = Object.keys(answers).length
  const progress = questions.length ? Math.round((answeredCount / questions.length) * 100) : 0

  const submit = async () => {
    setSubmitted(true)
    if (artifactId) {
      await saveSession.mutateAsync(answers)
    }
  }

  const reset = () => {
    setAnswers({})
    setSubmitted(false)
    setShowHints({})
  }

  if (questions.length === 0) {
    return (
      <div className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
        暂未找到可练习的题目
      </div>
    )
  }

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-5">
      <div className="sticky top-0 z-10 rounded-lg border bg-background/95 p-4 backdrop-blur">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ListChecks className="h-5 w-5 text-primary" />
            <div>
              <h3 className="text-lg font-semibold">{data.title || '知识测试'}</h3>
              <p className="text-xs text-muted-foreground">
                已完成 {answeredCount}/{questions.length}
              </p>
            </div>
          </div>
          {submitted ? (
            <div className="flex items-center gap-3">
              <span className={cn('text-sm font-semibold', score / questions.length >= 0.6 ? 'text-emerald-600' : 'text-amber-600')}>
                得分：{score}/{questions.length}
              </span>
              <Button variant="outline" size="sm" onClick={reset}>
                <RotateCcw className="mr-2 h-4 w-4" />
                重新测试
              </Button>
            </div>
          ) : (
            <Button onClick={submit} disabled={answeredCount < questions.length || saveSession.isPending}>
              提交答案
            </Button>
          )}
        </div>
        <Progress value={submitted ? 100 : progress} className="mt-3 h-2" />
      </div>

      {questions.map((question, questionIndex) => {
        const selected = answers[question.id]
        const isCorrect = selected === question.correctAnswer
        const isWrong = submitted && selected !== undefined && !isCorrect
        const hints = question.hints ?? []

        return (
          <Card
            key={question.id}
            className={cn(
              'transition-colors',
              submitted && isCorrect && 'border-emerald-200 bg-emerald-50/40 dark:bg-emerald-950/20',
              isWrong && 'border-red-200 bg-red-50/40 dark:bg-red-950/20'
            )}
          >
            <CardHeader className="pb-3">
              <CardTitle className="flex gap-3 text-base leading-relaxed">
                <span className="text-muted-foreground">{questionIndex + 1}.</span>
                <span>{question.questionText}</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <RadioGroup
                value={selected?.toString()}
                onValueChange={(value) =>
                  setAnswers((current) => ({ ...current, [question.id]: Number(value) }))
                }
                disabled={submitted}
                className="space-y-3"
              >
                {question.options.map((option, optionIndex) => {
                  const optionId = `${question.id}-${optionIndex}`
                  const isSelected = selected === optionIndex
                  const isCorrectOption = submitted && optionIndex === question.correctAnswer

                  return (
                    <div
                      key={optionId}
                      className={cn(
                        'flex items-center gap-3 rounded-lg border p-3 transition-colors',
                        isSelected && !submitted && 'border-primary bg-primary/5',
                        isCorrectOption && 'border-emerald-500 bg-emerald-50 text-emerald-950 dark:bg-emerald-950/30 dark:text-emerald-100',
                        isSelected && submitted && !isCorrect && 'border-red-500 bg-red-50 text-red-950 dark:bg-red-950/30 dark:text-red-100',
                        !submitted && 'hover:bg-accent/50'
                      )}
                    >
                      <RadioGroupItem value={optionIndex.toString()} id={optionId} />
                      <Label htmlFor={optionId} className="flex flex-1 cursor-pointer items-center justify-between gap-3 font-normal">
                        <span>{option}</span>
                        {isCorrectOption ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : null}
                        {isSelected && submitted && !isCorrect ? <XCircle className="h-4 w-4 text-red-600" /> : null}
                      </Label>
                    </div>
                  )
                })}
              </RadioGroup>

              {!submitted && hints.length > 0 ? (
                <div className="space-y-2">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => setShowHints((current) => ({ ...current, [question.id]: !current[question.id] }))}
                  >
                    <Lightbulb className="mr-2 h-4 w-4" />
                    {showHints[question.id] ? '收起提示' : '查看提示'}
                  </Button>
                  {showHints[question.id] ? (
                    <div className="rounded-md border bg-muted/30 p-3 text-xs text-muted-foreground">
                      {hints.map((hint, index) => (
                        <p key={index}>{hint}</p>
                      ))}
                    </div>
                  ) : null}
                </div>
              ) : null}

              {submitted ? (
                <div className="rounded-md border bg-muted/40 p-3 text-sm">
                  <div className="flex gap-2">
                    <HelpCircle className="mt-0.5 h-4 w-4 text-muted-foreground" />
                    <div>
                      <p className="font-medium">解析</p>
                      <p className="mt-1 text-muted-foreground">{question.explanation || '暂无解析。'}</p>
                      {question.metadata?.timeRange ? (
                        <p className="mt-2 text-xs text-muted-foreground">时间：{question.metadata.timeRange}</p>
                      ) : null}
                    </div>
                  </div>
                </div>
              ) : null}
            </CardContent>
          </Card>
        )
      })}
    </div>
  )
}
