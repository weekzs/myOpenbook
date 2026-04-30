'use client'

import { useEffect, useMemo, useState } from 'react'
import { Check, ChevronsUpDown, Loader2, Play } from 'lucide-react'
import { toast } from 'sonner'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from '@/components/ui/command'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { cn } from '@/lib/utils'
import { useEdgeVoices, usePreviewEdgeVoice } from '@/lib/hooks/use-edge-tts'

interface EdgeVoiceSelectProps {
  value: string
  onChange: (value: string) => void
  disabled?: boolean
}

const LAST_EDGE_VOICE_KEY = 'lingyi:last-edge-voice'

export function EdgeVoiceSelect({ value, onChange, disabled }: EdgeVoiceSelectProps) {
  const [open, setOpen] = useState(false)
  const { data: voices = [], isLoading } = useEdgeVoices()
  const preview = usePreviewEdgeVoice()

  useEffect(() => {
    if (value || typeof window === 'undefined') return
    const last = window.localStorage.getItem(LAST_EDGE_VOICE_KEY)
    if (last) onChange(last)
  }, [onChange, value])

  const selected = useMemo(
    () => voices.find((voice) => voice.id === value),
    [value, voices]
  )

  const groups = useMemo(() => {
    const grouped = new Map<string, typeof voices>()
    for (const voice of voices) {
      const label = voice.locale === 'zh-CN'
        ? '普通话'
        : voice.locale === 'zh-HK'
          ? '粤语'
          : voice.locale === 'zh-TW'
            ? '台湾国语'
            : voice.region
      grouped.set(label, [...(grouped.get(label) ?? []), voice])
    }
    return [...grouped.entries()]
  }, [voices])

  const chooseVoice = (voiceId: string) => {
    onChange(voiceId)
    if (typeof window !== 'undefined') {
      window.localStorage.setItem(LAST_EDGE_VOICE_KEY, voiceId)
    }
    setOpen(false)
  }

  const playPreview = async () => {
    if (!value) return
    try {
      const blob = await preview.mutateAsync({ voiceId: value })
      const audioUrl = URL.createObjectURL(blob)
      const audio = new Audio(audioUrl)
      audio.onended = () => URL.revokeObjectURL(audioUrl)
      await audio.play()
    } catch (error) {
      toast.error(error instanceof Error ? error.message : '音色试听失败')
    }
  }

  return (
    <div className="flex gap-2">
      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <Button
            type="button"
            variant="outline"
            role="combobox"
            aria-expanded={open}
            disabled={disabled || isLoading}
            className="min-w-0 flex-1 justify-between"
          >
            <span className="truncate">
              {isLoading
                ? '加载中文音色...'
                : selected
                  ? `${selected.display_name_zh} · ${selected.region} · ${selected.gender === 'Female' ? '女声' : '男声'}`
                  : '选择中文音色'}
            </span>
            <ChevronsUpDown className="h-4 w-4 opacity-50" />
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-[360px] p-0" align="start">
          <Command>
            <CommandInput placeholder="搜索女声、男声、地区或音色名" />
            <CommandList>
              <CommandEmpty>没有匹配的中文音色</CommandEmpty>
              {groups.map(([group, groupVoices]) => (
                <CommandGroup key={group} heading={group}>
                  {groupVoices.map((voice) => (
                    <CommandItem
                      key={voice.id}
                      value={[voice.display_name_zh, voice.id, voice.region, voice.gender, ...voice.keywords].join(' ')}
                      onSelect={() => chooseVoice(voice.id)}
                    >
                      <Check className={cn('h-4 w-4', value === voice.id ? 'opacity-100' : 'opacity-0')} />
                      <span className="flex min-w-0 flex-1 flex-col">
                        <span className="truncate font-medium">{voice.display_name_zh}</span>
                        <span className="truncate text-xs text-muted-foreground">{voice.id}</span>
                      </span>
                      <Badge variant="secondary" className="shrink-0">
                        {voice.gender === 'Female' ? '女声' : '男声'}
                      </Badge>
                    </CommandItem>
                  ))}
                </CommandGroup>
              ))}
            </CommandList>
          </Command>
        </PopoverContent>
      </Popover>
      <Button
        type="button"
        variant="outline"
        size="icon"
        onClick={playPreview}
        disabled={!value || preview.isPending}
        title="试听"
      >
        {preview.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
      </Button>
    </div>
  )
}
