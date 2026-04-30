'use client'

import { useState } from 'react'
import { CheckCircle2, Loader2, PlugZap, Save, XCircle } from 'lucide-react'
import { toast } from 'sonner'

import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useApplyModelQuickConfig, useTestModelQuickConfig } from '@/lib/hooks/use-model-quick-config'

export function ModelQuickConfigCard() {
  const [baseUrl, setBaseUrl] = useState('')
  const [apiKey, setApiKey] = useState('')
  const [modelName, setModelName] = useState('')
  const [embeddingModelName, setEmbeddingModelName] = useState('')
  const [setAsDefault, setSetAsDefault] = useState(true)
  const [message, setMessage] = useState<{ success: boolean; text: string } | null>(null)

  const testConfig = useTestModelQuickConfig()
  const applyConfig = useApplyModelQuickConfig()
  const isBusy = testConfig.isPending || applyConfig.isPending
  const canRun = baseUrl.trim() && apiKey.trim() && modelName.trim()

  const payload = {
    base_url: baseUrl.trim(),
    api_key: apiKey.trim(),
    model_name: modelName.trim(),
    embedding_model_name: embeddingModelName.trim() || undefined,
    set_as_default: setAsDefault,
  }

  const runTest = async () => {
    try {
      const result = await testConfig.mutateAsync(payload)
      setMessage({ success: result.success, text: result.message })
      if (result.success) toast.success('模型连接测试通过')
    } catch (error) {
      const text = error instanceof Error ? error.message : '模型连接测试失败'
      setMessage({ success: false, text })
    }
  }

  const runApply = async () => {
    try {
      const result = await applyConfig.mutateAsync(payload)
      setMessage({ success: result.success, text: result.message })
      if (result.success) toast.success('模型配置已保存')
    } catch (error) {
      const text = error instanceof Error ? error.message : '模型配置保存失败'
      setMessage({ success: false, text })
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg">
          <PlugZap className="h-5 w-5 text-primary" />
          快速模型配置
        </CardTitle>
        <CardDescription>
          填入 OpenAI-compatible API 地址、Key 和模型名，测试通过后直接注册为常用默认模型。
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-4 md:grid-cols-2">
          <div className="grid gap-2">
            <Label htmlFor="quick-base-url">API 地址</Label>
            <Input
              id="quick-base-url"
              value={baseUrl}
              onChange={(event) => setBaseUrl(event.target.value)}
              placeholder="https://api.example.com/v1"
            />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="quick-api-key">API Key</Label>
            <Input
              id="quick-api-key"
              type="password"
              value={apiKey}
              onChange={(event) => setApiKey(event.target.value)}
              placeholder="sk-..."
            />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="quick-model-name">聊天/笔记模型</Label>
            <Input
              id="quick-model-name"
              value={modelName}
              onChange={(event) => setModelName(event.target.value)}
              placeholder="deepseek-chat"
            />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="quick-embedding-model">Embedding 模型（可选）</Label>
            <Input
              id="quick-embedding-model"
              value={embeddingModelName}
              onChange={(event) => setEmbeddingModelName(event.target.value)}
              placeholder="text-embedding-3-small"
            />
          </div>
        </div>

        <label className="flex items-center gap-3 text-sm">
          <Checkbox checked={setAsDefault} onCheckedChange={(checked) => setSetAsDefault(checked === true)} />
          测试通过后设为默认模型
        </label>

        {message ? (
          <Alert variant={message.success ? 'default' : 'destructive'}>
            {message.success ? <CheckCircle2 className="h-4 w-4" /> : <XCircle className="h-4 w-4" />}
            <AlertTitle>{message.success ? '测试通过' : '需要处理'}</AlertTitle>
            <AlertDescription>{message.text}</AlertDescription>
          </Alert>
        ) : null}

        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={runTest} disabled={!canRun || isBusy}>
            {testConfig.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <PlugZap className="h-4 w-4" />}
            测试连接
          </Button>
          <Button onClick={runApply} disabled={!canRun || isBusy}>
            {applyConfig.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            保存并应用
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}
