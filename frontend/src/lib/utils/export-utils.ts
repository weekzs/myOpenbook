import { getApiUrl } from '@/lib/config'

const WINDOWS_FILENAME_RESERVED = /[<>:"/\\|?*\x00-\x1F]/g

/**
 * Triggers a browser download for the given content as a file.
 */
export function downloadFile(content: string, filename: string, mimeType: string) {
  const blob = new Blob([content], { type: mimeType })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

function safeFilename(title: string, extension: string) {
  const base = (title || 'note')
    .trim()
    .replace(WINDOWS_FILENAME_RESERVED, '_')
    .replace(/\s+/g, '_')
    .replace(/\.+$/g, '')
    .slice(0, 80)

  return `${base || 'note'}.${extension}`
}

function escapeHtml(value: string) {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

async function resolveExportContent(content: string) {
  if (!content.includes('](/api/')) {
    return content
  }

  let baseUrl = ''
  try {
    baseUrl = await getApiUrl()
  } catch {
    baseUrl = ''
  }

  const origin = typeof window !== 'undefined' ? window.location.origin : ''
  const base = baseUrl || origin
  if (!base) {
    return content
  }

  return content.replace(/\]\((\/api\/[^)]+)\)/g, (_match, path: string) => {
    const absoluteUrl = new URL(path, base).toString()
    return `](${absoluteUrl})`
  })
}

function markdownToBasicHtml(markdown: string) {
  return markdown
    .split('\n')
    .map((line) => {
      const imageMatch = line.match(/^!\[(.*?)\]\((.*?)\)$/)
      if (imageMatch) {
        const [, alt, src] = imageMatch
        return `<figure><img src="${escapeHtml(src)}" alt="${escapeHtml(alt)}" /><figcaption>${escapeHtml(alt)}</figcaption></figure>`
      }

      const linkOnlyMatch = line.match(/^\[(.*?)\]\((.*?)\)$/)
      if (linkOnlyMatch) {
        const [, label, href] = linkOnlyMatch
        return `<p><a href="${escapeHtml(href)}">${escapeHtml(label)}</a></p>`
      }

      const safeLine = escapeHtml(line)
      if (safeLine.startsWith('### ')) return `<h3>${safeLine.slice(4)}</h3>`
      if (safeLine.startsWith('## ')) return `<h2>${safeLine.slice(3)}</h2>`
      if (safeLine.startsWith('# ')) return `<h1>${safeLine.slice(2)}</h1>`
      if (safeLine.startsWith('> ')) return `<blockquote>${safeLine.slice(2)}</blockquote>`
      if (safeLine.startsWith('- ')) return `<p>&bull; ${safeLine.slice(2)}</p>`
      if (!line.trim()) return '<br>'
      return `<p>${safeLine}</p>`
    })
    .join('\n')
}

/**
 * Exports a note to Markdown format.
 */
export async function exportToMarkdown(title: string, content: string) {
  const resolvedContent = await resolveExportContent(content)
  downloadFile(resolvedContent, safeFilename(title, 'md'), 'text/markdown;charset=utf-8')
}

/**
 * Exports a note to HTML format.
 */
export async function exportToHtml(title: string, content: string) {
  const safeTitle = escapeHtml(title || 'Untitled Note')
  const resolvedContent = await resolveExportContent(content)
  const body = markdownToBasicHtml(resolvedContent)
  const html = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>${safeTitle}</title>
  <style>
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      line-height: 1.6;
      color: #222;
      max-width: 860px;
      margin: 0 auto;
      padding: 2rem;
      background-color: #fff;
    }
    h1, h2, h3 { line-height: 1.3; }
    h1 { border-bottom: 1px solid #e5e7eb; padding-bottom: 0.5rem; }
    blockquote { border-left: 4px solid #d1d5db; margin: 1rem 0; padding-left: 1rem; color: #4b5563; }
    p { margin: 0.6rem 0; }
    figure { margin: 1.25rem 0; }
    img { display: block; max-width: 100%; height: auto; border: 1px solid #e5e7eb; border-radius: 6px; }
    figcaption { margin-top: 0.4rem; font-size: 0.85rem; color: #6b7280; }
    a { color: #2563eb; }
    .footer { margin-top: 3rem; font-size: 0.8rem; color: #6b7280; border-top: 1px solid #e5e7eb; padding-top: 1rem; }
  </style>
</head>
<body>
  <h1>${safeTitle}</h1>
  <main>${body}</main>
  <div class="footer">Exported from LingYiNotebook</div>
</body>
</html>
`
  downloadFile(html, safeFilename(title, 'html'), 'text/html;charset=utf-8')
}
