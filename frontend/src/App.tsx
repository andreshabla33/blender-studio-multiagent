import { useState, useCallback, useMemo, useEffect } from 'react'
import ChatPanel, { ChatMessage } from './components/ChatPanel'
import ViewportPanel from './components/ViewportPanel'
import ToolsSidebar from './components/ToolsSidebar'
import SettingsModal from './components/SettingsModal'
import VerificationBadge from './components/VerificationBadge'
import ToastContainer, { ToastItem } from './components/Toast'
import ScreenshotGallery, { ScreenshotEntry } from './components/ScreenshotGallery'
import ChatHistory, { ChatSession } from './components/ChatHistory'
import { useWebSocket, WSMessage } from './hooks/useWebSocket'
import { useBlenderStatus } from './hooks/useBlenderStatus'
import { useKeyboardShortcuts } from './hooks/useKeyboardShortcuts'
import { Hexagon, DollarSign, Images, History } from 'lucide-react'

interface CostData {
  sessionTokens: number
  sessionCostUsd: number
}

interface VerificationData {
  passed: boolean
  confidence: number
  observations: string
  issues: string[]
  suggestion: string | null
  step?: number
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [screenshot, setScreenshot] = useState<string | null>(null)
  const [isProcessing, setIsProcessing] = useState(false)
  const [screenshotLoading, setScreenshotLoading] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [cost, setCost] = useState<CostData>({ sessionTokens: 0, sessionCostUsd: 0 })
  const [lastVerification, setLastVerification] = useState<VerificationData | null>(null)
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const [screenshotHistory, setScreenshotHistory] = useState<ScreenshotEntry[]>([])
  const [galleryOpen, setGalleryOpen] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [currentSessionId, setCurrentSessionId] = useState<number | null>(null)
  const [currentModel, setCurrentModel] = useState(import.meta.env.VITE_DEFAULT_MODEL || 'gemini/gemini-3-pro-preview')
  const [awaitingPlanApproval, setAwaitingPlanApproval] = useState(false)

  const blender = useBlenderStatus()

  // Cargar modelo actual del backend al inicio
  useEffect(() => {
    fetch('/api/settings/keys')
      .then((r) => r.json())
      .then((data) => {
        if (data.preferred_model) setCurrentModel(data.preferred_model)
      })
      .catch(() => {})
  }, [])

  const addToast = useCallback((type: ToastItem['type'], message: string) => {
    const id = `toast-${Date.now()}-${Math.random()}`
    setToasts((prev) => [...prev, { id, type, message }])
  }, [])

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  const handleWSMessage = useCallback((msg: WSMessage) => {
    switch (msg.type) {
      case 'session_created': {
        const newSid = msg.session_id as number
        if (newSid) setCurrentSessionId(newSid)
        break
      }

      case 'session_loaded': {
        const sid = msg.session_id as number
        if (sid) setCurrentSessionId(sid)
        break
      }

      case 'session_cleared':
        setCurrentSessionId(null)
        break

      case 'screenshot_ready':
        // Best practice: WS solo envía señal, frontend hace fetch por REST (evita overflow en proxies)
        fetch('/api/blender/screenshot')
          .then((r) => r.json())
          .then((data) => {
            if (data.image_base64) {
              setScreenshot(data.image_base64)
              setScreenshotLoading(false)
              setScreenshotHistory((prev) => [
                ...prev,
                {
                  id: `ss-${Date.now()}`,
                  image_base64: data.image_base64,
                  timestamp: new Date(),
                },
              ])
            }
          })
          .catch(() => setScreenshotLoading(false))
        break

      case 'status': {
        const statusMsg = msg.message as string
        // Reset plan approval when backend confirms plan was approved
        if (statusMsg.includes('Plan aprobado')) {
          setAwaitingPlanApproval(false)
        }
        setMessages((prev) => [
          ...prev,
          {
            id: `sys-${Date.now()}-${Math.random()}`,
            role: 'system',
            content: statusMsg,
            timestamp: new Date(),
          },
        ])
        break
      }

      case 'step':
        setMessages((prev) => [
          ...prev,
          {
            id: `step-${msg.step}-${Date.now()}`,
            role: 'agent',
            content: msg.description as string,
            code: msg.code as string | undefined,
            timestamp: new Date(),
            step: msg.step as number,
            node: msg.node as string | undefined,
            status: msg.status as 'running' | 'done' | 'error',
          },
        ])
        break

      case 'verification': {
        const vData = msg.data as Record<string, unknown>
        const verification: VerificationData = {
          passed: vData.passed as boolean,
          confidence: vData.confidence as number,
          observations: vData.observations as string,
          issues: (vData.issues as string[]) || [],
          suggestion: (vData.suggestion as string | null) || null,
          step: vData.step as number | undefined,
        }
        setLastVerification(verification)
        setMessages((prev) => [
          ...prev,
          {
            id: `verify-${Date.now()}`,
            role: 'agent',
            content: verification.passed
              ? `✅ Verificación OK (${Math.round(verification.confidence * 100)}%): ${verification.observations}`
              : `⚠️ Verificación fallida (${Math.round(verification.confidence * 100)}%): ${verification.observations}${verification.issues.length ? '\nProblemas: ' + verification.issues.join(', ') : ''}`,
            timestamp: new Date(),
            status: verification.passed ? 'done' : 'error',
          },
        ])
        break
      }

      case 'cost': {
        const cData = msg.data as Record<string, unknown>
        setCost({
          sessionTokens: cData.session_tokens as number,
          sessionCostUsd: cData.session_cost_usd as number,
        })
        break
      }

      case 'result': {
        setIsProcessing(false)
        const rData = msg.data as Record<string, unknown>
        const summary = rData?.summary || rData?.answer || rData?.result || JSON.stringify(rData, null, 2)
        setMessages((prev) => [
          ...prev,
          {
            id: `result-${Date.now()}`,
            role: 'agent',
            content: typeof summary === 'string' ? summary : JSON.stringify(summary, null, 2),
            timestamp: new Date(),
            status: 'done',
          },
        ])
        addToast('success', typeof summary === 'string' ? summary.slice(0, 80) : 'Tarea completada')
        break
      }

      case 'plan_review': {
        const planSteps = msg.plan as string[]
        const awaitApproval = msg.awaiting_approval as boolean
        if (awaitApproval) {
          setAwaitingPlanApproval(true)
        }
        setMessages((prev) => [
          ...prev,
          {
            id: `plan-review-${Date.now()}`,
            role: 'agent',
            content: `📋 **Plan generado** (${planSteps?.length || 0} pasos). Revisa y aprueba para continuar.\n\n${planSteps?.map((s, i) => `**${i + 1}.** ${s}`).join('\n\n') || ''}`,
            timestamp: new Date(),
            node: 'plan_review',
            status: 'running',
          },
        ])
        break
      }

      case 'error':
        setIsProcessing(false)
        setAwaitingPlanApproval(false)
        setMessages((prev) => [
          ...prev,
          {
            id: `err-${Date.now()}`,
            role: 'agent',
            content: `❌ ${msg.message}`,
            timestamp: new Date(),
            status: 'error',
          },
        ])
        addToast('error', msg.message as string)
        break
    }
  }, [addToast])

  // WebSocket URL: VITE_API_URL para web deployment, o auto-detectar según entorno.
  // - Producción (VITE_API_URL definida o mismo host): usa wss:// relativo
  // - Dev local con Vite proxy (puerto 5173): conecta directo al backend :8000
  const apiUrl = import.meta.env.VITE_API_URL || ''
  const wsUrl = (() => {
    if (apiUrl) {
      // Web deployment: convertir http(s) URL a ws(s)
      return apiUrl.replace(/^http/, 'ws') + '/ws/chat'
    }
    const isProd = window.location.port === '8000' || window.location.port === ''
    return isProd
      ? `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws/chat`
      : `ws://localhost:8000/ws/chat`
  })()

  const { connected: wsConnected, send, sendChat, requestScreenshot, cancelPipeline, approvePlan, loadSession, newSession } = useWebSocket({
    url: wsUrl,
    onMessage: handleWSMessage,
  })

  const handleCancel = useCallback(() => {
    cancelPipeline()
    setIsProcessing(false)
    setAwaitingPlanApproval(false)
  }, [cancelPipeline])

  const handleApprovePlan = useCallback(() => {
    approvePlan()
    setAwaitingPlanApproval(false)
    setMessages((prev) => [
      ...prev,
      {
        id: `approve-${Date.now()}`,
        role: 'system',
        content: '✅ Plan aprobado. Ejecutando...',
        timestamp: new Date(),
      },
    ])
  }, [approvePlan])

  const handleEditPlan = useCallback(() => {
    cancelPipeline()
    setIsProcessing(false)
    setAwaitingPlanApproval(false)
    setMessages((prev) => [
      ...prev,
      {
        id: `edit-plan-${Date.now()}`,
        role: 'system',
        content: '✏️ Plan cancelado. Escribe tu prompt con los ajustes que deseas y envíalo de nuevo.',
        timestamp: new Date(),
      },
    ])
  }, [cancelPipeline])

  const handleSend = useCallback(
    (message: string, mode: 'direct' | 'autonomous') => {
      setMessages((prev) => [
        ...prev,
        {
          id: `user-${Date.now()}`,
          role: 'user',
          content: message,
          timestamp: new Date(),
        },
      ])
      setIsProcessing(true)
      sendChat(message, mode, currentSessionId)
    },
    [sendChat, currentSessionId]
  )

  const handleSelectSession = useCallback(async (session: ChatSession) => {
    try {
      const res = await fetch(`/api/sesiones/${session.id}/mensajes`)
      if (!res.ok) return
      const data = await res.json()
      const loaded: ChatMessage[] = data.map((m: Record<string, unknown>) => ({
        id: `db-${m.id}`,
        role: m.rol === 'user' ? 'user' : m.rol === 'system' ? 'system' : 'agent',
        content: m.contenido as string,
        code: (m.codigo as string) || undefined,
        timestamp: new Date(m.fecha_creacion as string),
        status: m.estado_paso === 'error' ? 'error' : m.estado_paso === 'running' ? 'done' : 'done',
        step: (m.numero_paso as number) || undefined,
        node: (m.nodo as string) || undefined,
      }))
      setMessages(loaded)
      setCurrentSessionId(session.id)
      setIsProcessing(false)
      setLastVerification(null)
      loadSession(session.id)
    } catch (e) {
      console.error('Error loading session:', e)
    }
  }, [loadSession])

  const handleNewSession = useCallback(() => {
    setMessages([])
    setCurrentSessionId(null)
    setIsProcessing(false)
    setLastVerification(null)
    newSession()
  }, [newSession])

  const handleModelChange = useCallback(async (model: string) => {
    setCurrentModel(model)
    try {
      await fetch('/api/settings/model', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ preferred: model, fallback: model }),
      })
    } catch (e) {
      console.error('Error changing model:', e)
    }
  }, [])

  const handleRefreshScreenshot = useCallback(() => {
    setScreenshotLoading(true)
    requestScreenshot()
  }, [requestScreenshot])

  const handleVerify = useCallback(() => {
    send({ type: 'verify', description: 'Verificar estado actual de la escena' })
  }, [send])

  const handleUndo = useCallback(async () => {
    try {
      const res = await fetch('/api/blender/undo', { method: 'POST' })
      const data = await res.json()
      if (data.screenshot_updated) {
        fetch('/api/blender/screenshot')
          .then((r) => r.json())
          .then((d) => { if (d.image_base64) setScreenshot(d.image_base64) })
          .catch(() => {})
      }
      addToast('info', 'Undo aplicado')
    } catch (e) {
      addToast('error', 'Error en undo')
    }
  }, [addToast])

  const handleRedo = useCallback(async () => {
    try {
      const res = await fetch('/api/blender/redo', { method: 'POST' })
      const data = await res.json()
      if (data.screenshot_updated) {
        fetch('/api/blender/screenshot')
          .then((r) => r.json())
          .then((d) => { if (d.image_base64) setScreenshot(d.image_base64) })
          .catch(() => {})
      }
      addToast('info', 'Redo aplicado')
    } catch (e) {
      addToast('error', 'Error en redo')
    }
  }, [addToast])

  const handleFrameAll = useCallback(async () => {
    try {
      await fetch('/api/blender/frame-all', { method: 'POST' })
      handleRefreshScreenshot()
    } catch (e) {
      addToast('error', 'Error en frame all')
    }
  }, [handleRefreshScreenshot, addToast])

  // Keyboard shortcuts
  const shortcuts = useMemo(() => ({
    'ctrl+enter': () => { /* focus chat input — handled by ChatPanel */ },
    'ctrl+s': () => handleRefreshScreenshot(),
    'ctrl+v': () => handleVerify(),
    'ctrl+z': () => handleUndo(),
    'ctrl+shift+z': () => handleRedo(),
    'ctrl+g': () => setGalleryOpen(true),
    'ctrl+h': () => setHistoryOpen((v) => !v),
    'ctrl+,': () => setSettingsOpen(true),
    'escape': () => { setSettingsOpen(false); setGalleryOpen(false); setHistoryOpen(false) },
  }), [handleRefreshScreenshot, handleVerify, handleUndo, handleRedo])
  useKeyboardShortcuts(shortcuts)

  return (
    <div className="h-screen flex flex-col bg-blender-bg text-blender-text">
      {/* Top Bar */}
      <header className="flex items-center justify-between px-4 py-2 border-b border-blender-border bg-blender-surface/50">
        <div className="flex items-center gap-2.5">
          <Hexagon size={20} className="text-blender-accent" />
          <h1 className="text-sm font-bold tracking-tight">BlenderAgent Studio</h1>
          <span className="text-[10px] text-blender-muted bg-blender-bg px-1.5 py-0.5 rounded">
            v0.7.0
          </span>
        </div>
        <div className="flex items-center gap-3">
          {/* History button */}
          <button
            onClick={() => setHistoryOpen(true)}
            className="flex items-center gap-1 px-2 py-0.5 rounded text-[10px] text-blender-muted hover:text-blender-text hover:bg-blender-hover transition-colors"
            title="Historial de chats (Ctrl+H)"
          >
            <History size={12} />
            <span>Historial</span>
          </button>
          {/* Gallery button */}
          <button
            onClick={() => setGalleryOpen(true)}
            className="flex items-center gap-1 px-2 py-0.5 rounded text-[10px] text-blender-muted hover:text-blender-text hover:bg-blender-hover transition-colors"
            title="Galería de screenshots (Ctrl+G)"
          >
            <Images size={12} />
            <span>{screenshotHistory.length}</span>
          </button>
          {/* Cost tracker */}
          {cost.sessionTokens > 0 && (
            <div className="flex items-center gap-1 bg-blender-bg px-2 py-0.5 rounded text-[10px] text-blender-muted">
              <DollarSign size={10} />
              <span>${cost.sessionCostUsd.toFixed(4)}</span>
              <span className="opacity-50">({(cost.sessionTokens / 1000).toFixed(1)}k tok)</span>
            </div>
          )}
          <div className="flex items-center gap-1.5">
            <div
              className={`w-2 h-2 rounded-full ${
                wsConnected ? 'bg-blender-success' : 'bg-blender-error'
              }`}
            />
            <span className="text-[10px] text-blender-muted">
              {wsConnected ? 'WebSocket' : 'Desconectado'}
            </span>
          </div>
          <div className="flex items-center gap-1.5">
            <div
              className={`w-2 h-2 rounded-full ${
                blender.connected ? 'bg-blender-success' : 'bg-blender-error'
              }`}
            />
            <span className="text-[10px] text-blender-muted">
              {blender.connected ? `Blender v${blender.blender_version}` : 'Blender offline'}
            </span>
          </div>
        </div>
      </header>

      {/* Main Layout */}
      <div className="flex-1 flex overflow-hidden">
        {/* Tools Sidebar (izquierda) */}
        <ToolsSidebar
          blenderConnected={blender.connected}
          blenderVersion={blender.blender_version}
          objectsCount={blender.objects_count}
          onOpenSettings={() => setSettingsOpen(true)}
        />

        {/* Viewport (centro) */}
        <div className="flex-1 min-w-0 border-x border-blender-border flex flex-col">
          <div className="flex-1">
            <ViewportPanel
              screenshot={screenshot}
              onRefresh={handleRefreshScreenshot}
              isLoading={screenshotLoading}
              onVerify={handleVerify}
              onUndo={handleUndo}
              onRedo={handleRedo}
              onFrameAll={handleFrameAll}
            />
          </div>
          {/* Verification badge overlay */}
          {lastVerification && (
            <VerificationBadge
              verification={lastVerification}
              onDismiss={() => setLastVerification(null)}
            />
          )}
        </div>

        {/* Chat (derecha) */}
        <div className="w-80 lg:w-96 flex-shrink-0">
          <ChatPanel
            messages={messages}
            onSend={handleSend}
            onCancel={handleCancel}
            isProcessing={isProcessing}
            currentModel={currentModel}
            onModelChange={handleModelChange}
            awaitingPlanApproval={awaitingPlanApproval}
            onApprovePlan={handleApprovePlan}
            onEditPlan={handleEditPlan}
          />
        </div>
      </div>

      {/* Settings Modal */}
      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        currentModel={currentModel}
        onModelChange={handleModelChange}
      />

      {/* Screenshot Gallery */}
      <ScreenshotGallery
        screenshots={screenshotHistory}
        onClear={() => setScreenshotHistory([])}
        open={galleryOpen}
        onClose={() => setGalleryOpen(false)}
      />

      {/* Chat History Sidebar */}
      <ChatHistory
        open={historyOpen}
        onClose={() => setHistoryOpen(false)}
        currentSessionId={currentSessionId}
        onSelectSession={handleSelectSession}
        onNewSession={handleNewSession}
      />

      {/* Toast Notifications */}
      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </div>
  )
}
