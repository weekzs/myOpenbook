'use client'

import { useMemo, useState } from 'react'
import { Check, ChevronLeft, ChevronRight, Layers3, RotateCw, X } from 'lucide-react'

import { AnkiData } from '@/lib/api/study'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { cn } from '@/lib/utils'

export function InteractiveFlashcards({ data }: { data: AnkiData }) {
  const [currentIndex, setCurrentIndex] = useState(0)
  const [isFlipped, setIsFlipped] = useState(false)
  const [ratings, setRatings] = useState<Record<string, 'known' | 'unknown'>>({})
  const cards = data.cards ?? []

  const stats = useMemo(() => {
    const known = Object.values(ratings).filter((value) => value === 'known').length
    const unknown = Object.values(ratings).filter((value) => value === 'unknown').length
    return { known, unknown }
  }, [ratings])

  const move = (direction: 1 | -1) => {
    setIsFlipped(false)
    setCurrentIndex((current) => (current + direction + cards.length) % cards.length)
  }

  const rate = (value: 'known' | 'unknown') => {
    const card = cards[currentIndex]
    if (!card) return
    setRatings((current) => ({ ...current, [card.id]: value }))
    if (cards.length > 1) {
      move(1)
    }
  }

  if (cards.length === 0) {
    return (
      <div className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
        暂未找到闪卡
      </div>
    )
  }

  const currentCard = cards[currentIndex]

  return (
    <div className="mx-auto flex max-w-2xl flex-col items-center gap-6 px-4 py-4">
      <div className="flex w-full flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Layers3 className="h-5 w-5 text-primary" />
          <div>
            <h3 className="text-lg font-semibold">{data.title || 'Anki 闪卡'}</h3>
            <p className="text-xs text-muted-foreground">
              已掌握 {stats.known}，需复习 {stats.unknown}
            </p>
          </div>
        </div>
        <Badge variant="outline">{currentIndex + 1} / {cards.length}</Badge>
      </div>

      <Progress value={((currentIndex + 1) / cards.length) * 100} className="h-2 w-full" />

      <button
        type="button"
        className="relative h-80 w-full max-w-lg [perspective:1000px]"
        onClick={() => setIsFlipped((value) => !value)}
      >
        <div
          className={cn(
            'relative h-full w-full cursor-pointer rounded-xl border bg-card shadow-sm transition-transform duration-500 [transform-style:preserve-3d]',
            isFlipped && '[transform:rotateY(180deg)]'
          )}
        >
          <div className="absolute inset-0 flex flex-col items-center justify-center p-8 text-center [backface-visibility:hidden]">
            <span className="absolute left-4 top-4 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              正面
            </span>
            <div className="text-xl font-medium leading-relaxed">{currentCard.front}</div>
            <div className="absolute bottom-4 flex items-center gap-1 text-xs text-muted-foreground">
              <RotateCw className="h-3 w-3" />
              点击翻面
            </div>
          </div>

          <div className="absolute inset-0 flex flex-col items-center justify-center rounded-xl bg-primary/5 p-8 text-center [backface-visibility:hidden] [transform:rotateY(180deg)]">
            <span className="absolute left-4 top-4 text-xs font-semibold uppercase tracking-wide text-primary/70">
              背面
            </span>
            <div className="text-lg leading-relaxed">{currentCard.back}</div>
            {currentCard.tags?.length ? (
              <div className="absolute bottom-12 flex flex-wrap justify-center gap-1">
                {currentCard.tags.map((tag) => (
                  <Badge key={tag} variant="secondary" className="text-[10px]">
                    {tag}
                  </Badge>
                ))}
              </div>
            ) : null}
            <div className="absolute bottom-4 flex items-center gap-1 text-xs text-primary/70">
              <RotateCw className="h-3 w-3" />
              点击翻面
            </div>
          </div>
        </div>
      </button>

      <div className="flex flex-wrap items-center justify-center gap-3">
        <Button variant="outline" size="icon" onClick={() => move(-1)} aria-label="上一张">
          <ChevronLeft className="h-5 w-5" />
        </Button>
        <Button variant="outline" onClick={() => rate('unknown')}>
          <X className="mr-2 h-4 w-4" />
          未掌握
        </Button>
        <Button onClick={() => rate('known')}>
          <Check className="mr-2 h-4 w-4" />
          已掌握
        </Button>
        <Button variant="outline" size="icon" onClick={() => move(1)} aria-label="下一张">
          <ChevronRight className="h-5 w-5" />
        </Button>
      </div>
    </div>
  )
}
