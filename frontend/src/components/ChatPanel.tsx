import { useState, useRef, useEffect, useCallback } from 'react'
import { Send, Bot, User, Code, Loader2, ArrowDown, Square, Check, Pencil } from 'lucide-react'
import ModelSelector from './ModelSelector'

export interface ChatMessage {
  id: string
  role: 'user' | 'agent' | 'system'
  content: string
  code?: string
  timestamp: Date
  status?: 'pending' | 'running' | 'done' | 'error'
  step?: number
  node?: string
}

interface ChatPanelProps {
  messages: ChatMessage[]
  onSend: (message: string, mode: 'direct' | 'autonomous') => void
  onCancel?: () => void
  isProcessing: boolean
  currentModel?: string
  onModelChange?: (model: string) => void
  awaitingPlanApproval?: boolean
  onApprovePlan?: () => void
  onEditPlan?: () => void
}

export default function ChatPanel({ messages, onSend, onCancel, isProcessing, currentModel, onModelChange, awaitingPlanApproval, onApprovePlan, onEditPlan }: ChatPanelProps) {
  const [input, setInput] = useState('')
  const [mode, setMode] = useState<'direct' | 'autonomous'>('autonomous')
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const scrollContainerRef = useRef<HTMLDivElement>(null)
  const [userScrolledUp, setUserScrolledUp] = useState(false)
  const programmaticScroll = useRef(false)

  const scrollToBottom = useCallback((instant = false) => {
    const el = scrollContainerRef.current
    if (!el) return
    programmaticScroll.current = true
    if (instant) {
      el.scrollTop = el.scrollHeight
    } else {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
    }
    setTimeout(() => { programmaticScroll.current = false }, 100)
  }, [])

  const handleScroll = useCallback(() => {
    if (programmaticScroll.current) return
    const el = scrollContainerRef.current
    if (!el) return
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 150
    setUserScrolledUp(!nearBottom)
  }, [])

  useEffect(() => {
    if (isProcessing) {
      scrollToBottom(true)
    } else if (!userScrolledUp) {
      scrollToBottom(false)
    }
  }, [messages, isProcessing, userScrolledUp, scrollToBottom])

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || isProcessing) return
    onSend(input.trim(), mode)
    setInput('')
  }

  return (
    <div className="flex flex-col h-full bg-blender-bg relative">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-blender-border">
        <h2 className="text-sm font-semibold text-blender-text">Chat</h2>
      </div>

      {/* Messages */}
      <div
        ref={scrollContainerRef}
        onScroll={handleScroll}
        className="flex-1 overflow-y-auto px-4 py-3 space-y-3 relative"
      >
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-blender-muted">
            <Bot size={40} className="mb-3 opacity-30" />
            <p className="text-sm">Escribe un prompt para empezar</p>
            <p className="text-xs mt-1 opacity-60">
              {mode === 'autonomous'
                ? 'Multi-Agent: Planner → Coder → Verifier'
                : 'Directo: ejecuta código en Blender'}
            </p>
          </div>
        )}

        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex gap-2.5 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            {msg.role !== 'user' && (
              <div className={`w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 ${
                msg.role === 'agent' ? 'bg-blender-accent/20' : 'bg-blender-surface'
              }`}>
                {msg.status === 'running' ? (
                  <Loader2 size={14} className="text-blender-accent animate-spin" />
                ) : (
                  <Bot size={14} className="text-blender-accent" />
                )}
              </div>
            )}

            <div
              className={`max-w-[85%] rounded-xl px-3.5 py-2.5 text-sm ${
                msg.role === 'user'
                  ? 'bg-blender-accent text-white rounded-br-sm'
                  : msg.role === 'system'
                  ? 'bg-blender-surface/50 text-blender-muted italic'
                  : 'bg-blender-surface text-blender-text rounded-bl-sm'
              }`}
            >
              {msg.step && (
                <div className="text-xs text-blender-accent font-medium mb-1">
                  Paso {msg.step}
                </div>
              )}
              <p className="whitespace-pre-wrap">{msg.content}</p>
              {msg.code && (
                <div className="mt-2 bg-black/30 rounded-lg p-2.5 overflow-x-auto">
                  <div className="flex items-center gap-1.5 text-xs text-blender-muted mb-1.5">
                    <Code size={12} />
                    <span>bpy</span>
                  </div>
                  <pre className="text-xs text-green-400 font-mono">{msg.code}</pre>
                </div>
              )}
            </div>

            {msg.role === 'user' && (
              <div className="w-7 h-7 rounded-full bg-blender-accent/30 flex items-center justify-center flex-shrink-0">
                <User size={14} className="text-blender-accent" />
              </div>
            )}
          </div>
        ))}

        {awaitingPlanApproval && onApprovePlan && (
          <div className="flex gap-2.5 items-start">
            <div className="w-7 h-7 rounded-full bg-blender-accent/20 flex items-center justify-center flex-shrink-0">
              <Bot size={14} className="text-blender-accent" />
            </div>
            <div className="bg-blender-surface border border-blender-border rounded-xl px-3.5 py-3 rounded-bl-sm max-w-[85%]">
              <p className="text-xs text-blender-muted mb-2.5">¿Deseas ejecutar este plan?</p>
              <div className="flex gap-2">
                <button
                  onClick={onApprovePlan}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-blender-accent hover:bg-blender-accent/80 text-white text-[11px] font-medium rounded-md transition-colors"
                >
                  <Check size={12} />
                  Aprobar
                </button>
                <button
                  onClick={onEditPlan}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-blender-surface border border-blender-border hover:bg-blender-hover text-blender-text text-[11px] font-medium rounded-md transition-colors"
                >
                  <Pencil size={12} />
                  Editar Plan
                </button>
              </div>
            </div>
          </div>
        )}

        {isProcessing && !awaitingPlanApproval && (
          <div className="flex gap-2.5">
            <div className="w-7 h-7 rounded-full bg-blender-accent/20 flex items-center justify-center">
              <Loader2 size={14} className="text-blender-accent animate-spin" />
            </div>
            <div className="bg-blender-surface rounded-xl px-3.5 py-2.5 rounded-bl-sm">
              <div className="flex gap-1">
                <span className="typing-dot w-1.5 h-1.5 bg-blender-muted rounded-full" />
                <span className="typing-dot w-1.5 h-1.5 bg-blender-muted rounded-full" />
                <span className="typing-dot w-1.5 h-1.5 bg-blender-muted rounded-full" />
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />

      </div>

      {/* Botón scroll to bottom — fuera del scroll container */}
      {userScrolledUp && !isProcessing && (
        <button
          onClick={() => { setUserScrolledUp(false); scrollToBottom(true) }}
          className="absolute left-1/2 -translate-x-1/2 bottom-20 z-20 flex items-center gap-1.5 px-3 py-1.5 bg-blender-accent text-white text-xs rounded-full shadow-lg hover:bg-blender-accent/80 transition-all"
        >
          <ArrowDown size={12} />
          Nuevos mensajes
        </button>
      )}

      {/* Input */}
      <form onSubmit={handleSubmit} className="px-4 py-3 border-t border-blender-border">
        <div className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              mode === 'autonomous'
                ? 'Describe qué quieres crear...'
                : 'Código bpy o comando...'
            }
            className="flex-1 bg-blender-surface border border-blender-border rounded-lg px-3.5 py-2.5 text-sm text-blender-text placeholder-blender-muted focus:outline-none focus:border-blender-accent transition-colors"
            disabled={isProcessing}
          />
          {isProcessing ? (
            <button
              type="button"
              onClick={onCancel}
              className="bg-red-600 hover:bg-red-500 text-white rounded-lg px-3.5 py-2.5 transition-colors flex items-center gap-1.5"
              title="Detener pipeline"
            >
              <Square size={14} fill="currentColor" />
            </button>
          ) : (
            <button
              type="submit"
              disabled={!input.trim()}
              className="bg-blender-accent hover:bg-blender-accent/80 disabled:opacity-30 disabled:cursor-not-allowed text-white rounded-lg px-3.5 py-2.5 transition-colors"
            >
              <Send size={16} />
            </button>
          )}
        </div>
        {/* Model selector + Mode toggle */}
        <div className="flex items-center justify-between mt-2 px-0.5">
          <div className="flex items-center gap-2">
            {currentModel && onModelChange && (
              <ModelSelector
                value={currentModel}
                onChange={onModelChange}
                disabled={isProcessing}
              />
            )}
          </div>
          <div className="flex gap-0.5 bg-blender-surface rounded-lg p-0.5">
            <button
              type="button"
              onClick={() => setMode('direct')}
              className={`px-2 py-0.5 text-[10px] rounded-md transition-colors ${
                mode === 'direct'
                  ? 'bg-blender-accent text-white'
                  : 'text-blender-muted hover:text-blender-text'
              }`}
            >
              Directo
            </button>
            <button
              type="button"
              onClick={() => setMode('autonomous')}
              className={`px-2 py-0.5 text-[10px] rounded-md transition-colors ${
                mode === 'autonomous'
                  ? 'bg-blender-accent text-white'
                  : 'text-blender-muted hover:text-blender-text'
              }`}
            >
              Multi-Agent
            </button>
          </div>
        </div>
        <p className="text-[10px] text-blender-muted mt-1 px-1">
          {mode === 'autonomous'
            ? 'Multi-Agent: Planner → Coder → Verifier (requiere API key)'
            : 'Directo: ejecuta código Python en Blender'}
        </p>
      </form>
    </div>
  )
}
