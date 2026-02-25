import { useState, useEffect, useCallback, useRef, useMemo } from 'react'
import { X, Plus, MessageSquare, Clock, Trash2, Search, Check, Pencil } from 'lucide-react'

export interface ChatSession {
  id: number
  titulo: string
  descripcion: string | null
  modelo_llm: string | null
  estado: string
  fecha_creacion: string
  fecha_actualizacion: string
}

interface ChatHistoryProps {
  open: boolean
  onClose: () => void
  currentSessionId: number | null
  onSelectSession: (session: ChatSession) => void
  onNewSession: () => void
}

type TimeGroup = 'Hoy' | 'Ayer' | 'Últimos 7 días' | 'Últimos 30 días' | 'Anteriores'

function getTimeGroup(dateStr: string): TimeGroup {
  const d = new Date(dateStr)
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const yesterday = new Date(today.getTime() - 86400000)
  const week = new Date(today.getTime() - 7 * 86400000)
  const month = new Date(today.getTime() - 30 * 86400000)

  if (d >= today) return 'Hoy'
  if (d >= yesterday) return 'Ayer'
  if (d >= week) return 'Últimos 7 días'
  if (d >= month) return 'Últimos 30 días'
  return 'Anteriores'
}

function formatRelativeDate(dateStr: string): string {
  const d = new Date(dateStr)
  const now = new Date()
  const diffMs = now.getTime() - d.getTime()
  const diffMins = Math.floor(diffMs / 60000)
  const diffHours = Math.floor(diffMs / 3600000)
  const diffDays = Math.floor(diffMs / 86400000)

  if (diffMins < 1) return 'ahora'
  if (diffMins < 60) return `hace ${diffMins}m`
  if (diffHours < 24) return `hace ${diffHours}h`
  if (diffDays < 7) return `hace ${diffDays}d`
  return d.toLocaleDateString('es', { day: 'numeric', month: 'short' })
}

export default function ChatHistory({
  open,
  onClose,
  currentSessionId,
  onSelectSession,
  onNewSession,
}: ChatHistoryProps) {
  const [sessions, setSessions] = useState<ChatSession[]>([])
  const [loading, setLoading] = useState(false)
  const [search, setSearch] = useState('')
  const [renamingId, setRenamingId] = useState<number | null>(null)
  const [renameValue, setRenameValue] = useState('')
  const searchRef = useRef<HTMLInputElement>(null)
  const renameRef = useRef<HTMLInputElement>(null)
  const debounceRef = useRef<ReturnType<typeof setTimeout>>(undefined)

  const fetchSessions = useCallback(async (query?: string) => {
    setLoading(true)
    try {
      const url = query
        ? `/api/sesiones?buscar=${encodeURIComponent(query)}`
        : '/api/sesiones'
      const res = await fetch(url)
      if (res.ok) {
        const data = await res.json()
        setSessions(data)
      }
    } catch (e) {
      console.error('Error fetching sessions:', e)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (open) {
      fetchSessions()
      setSearch('')
      setRenamingId(null)
    }
  }, [open, fetchSessions])

  useEffect(() => {
    if (open && searchRef.current) {
      searchRef.current.focus()
    }
  }, [open])

  useEffect(() => {
    if (renamingId && renameRef.current) {
      renameRef.current.focus()
      renameRef.current.select()
    }
  }, [renamingId])

  const handleSearchChange = useCallback((value: string) => {
    setSearch(value)
    if (debounceRef.current) clearTimeout(debounceRef.current)
    debounceRef.current = setTimeout(() => {
      fetchSessions(value || undefined)
    }, 300)
  }, [fetchSessions])

  const handleDelete = useCallback(async (e: React.MouseEvent, sessionId: number) => {
    e.stopPropagation()
    try {
      const res = await fetch(`/api/sesiones/${sessionId}`, { method: 'DELETE' })
      if (res.ok) {
        setSessions((prev) => prev.filter((s) => s.id !== sessionId))
      }
    } catch (e) {
      console.error('Error deleting session:', e)
    }
  }, [])

  const handleRenameStart = useCallback((e: React.MouseEvent, session: ChatSession) => {
    e.stopPropagation()
    setRenamingId(session.id)
    setRenameValue(session.titulo || '')
  }, [])

  const handleRenameConfirm = useCallback(async (e: React.MouseEvent | React.KeyboardEvent, sessionId: number) => {
    e.stopPropagation()
    if (!renameValue.trim()) {
      setRenamingId(null)
      return
    }
    try {
      const res = await fetch(`/api/sesiones/${sessionId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ titulo: renameValue.trim() }),
      })
      if (res.ok) {
        setSessions((prev) =>
          prev.map((s) => s.id === sessionId ? { ...s, titulo: renameValue.trim() } : s)
        )
      }
    } catch (e) {
      console.error('Error renaming session:', e)
    } finally {
      setRenamingId(null)
    }
  }, [renameValue])

  const handleRenameCancel = useCallback((e: React.MouseEvent) => {
    e.stopPropagation()
    setRenamingId(null)
  }, [])

  const groupedSessions = useMemo(() => {
    const groups: Record<TimeGroup, ChatSession[]> = {
      'Hoy': [],
      'Ayer': [],
      'Últimos 7 días': [],
      'Últimos 30 días': [],
      'Anteriores': [],
    }
    for (const s of sessions) {
      const group = getTimeGroup(s.fecha_actualizacion)
      groups[group].push(s)
    }
    return groups
  }, [sessions])

  const groupOrder: TimeGroup[] = ['Hoy', 'Ayer', 'Últimos 7 días', 'Últimos 30 días', 'Anteriores']

  if (!open) return null

  return (
    <div className="fixed inset-0 z-40 flex">
      {/* Backdrop */}
      <div className="absolute inset-0 bg-black/50" onClick={onClose} />

      {/* Sidebar LEFT */}
      <div className="relative w-80 h-full bg-blender-surface border-r border-blender-border flex flex-col shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between px-4 py-3 border-b border-blender-border">
          <h2 className="text-sm font-semibold flex items-center gap-2">
            <MessageSquare size={14} />
            Historial de Chats
          </h2>
          <button
            onClick={onClose}
            className="p-1 rounded hover:bg-blender-hover transition-colors"
          >
            <X size={14} />
          </button>
        </div>

        {/* New Session Button */}
        <div className="px-3 py-2 border-b border-blender-border">
          <button
            onClick={() => { onNewSession(); onClose() }}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded bg-blender-accent/20 text-blender-accent hover:bg-blender-accent/30 transition-colors text-xs font-medium"
          >
            <Plus size={12} />
            Nueva Sesión
          </button>
        </div>

        {/* Search */}
        <div className="px-3 py-2 border-b border-blender-border">
          <div className="relative">
            <Search size={12} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-blender-muted" />
            <input
              ref={searchRef}
              type="text"
              value={search}
              onChange={(e) => handleSearchChange(e.target.value)}
              placeholder="Buscar conversaciones..."
              className="w-full pl-7 pr-3 py-1.5 rounded bg-blender-bg border border-blender-border text-xs text-blender-text placeholder:text-blender-muted/50 focus:outline-none focus:border-blender-accent/50"
            />
          </div>
        </div>

        {/* Sessions List (grouped by time) */}
        <div className="flex-1 overflow-y-auto">
          {loading ? (
            <div className="flex items-center justify-center py-8 text-blender-muted text-xs">
              Cargando...
            </div>
          ) : sessions.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-8 text-blender-muted text-xs gap-2">
              <MessageSquare size={20} className="opacity-30" />
              <span>{search ? 'Sin resultados' : 'No hay sesiones guardadas'}</span>
            </div>
          ) : (
            <div className="py-1">
              {groupOrder.map((groupName) => {
                const items = groupedSessions[groupName]
                if (items.length === 0) return null
                return (
                  <div key={groupName}>
                    {/* Group header */}
                    <div className="px-3 pt-3 pb-1">
                      <span className="text-[10px] font-semibold text-blender-muted uppercase tracking-wider">
                        {groupName}
                      </span>
                    </div>
                    {items.map((session) => (
                      <div
                        key={session.id}
                        role="button"
                        tabIndex={0}
                        onClick={() => { onSelectSession(session); onClose() }}
                        onKeyDown={(e) => { if (e.key === 'Enter') { onSelectSession(session); onClose() } }}
                        className={`w-full text-left px-3 py-2 hover:bg-blender-hover transition-colors group cursor-pointer ${
                          currentSessionId === session.id
                            ? 'bg-blender-accent/15 border-l-2 border-l-blender-accent'
                            : 'border-l-2 border-l-transparent'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-1.5">
                          <div className="min-w-0 flex-1">
                            {renamingId === session.id ? (
                              <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                                <input
                                  ref={renameRef}
                                  type="text"
                                  value={renameValue}
                                  onChange={(e) => setRenameValue(e.target.value)}
                                  onKeyDown={(e) => {
                                    if (e.key === 'Enter') handleRenameConfirm(e, session.id)
                                    if (e.key === 'Escape') setRenamingId(null)
                                  }}
                                  className="flex-1 min-w-0 px-1.5 py-0.5 rounded bg-blender-bg border border-blender-accent/50 text-xs text-blender-text focus:outline-none"
                                />
                                <button
                                  onClick={(e) => handleRenameConfirm(e, session.id)}
                                  className="p-0.5 rounded hover:bg-blender-success/20 text-blender-success"
                                >
                                  <Check size={10} />
                                </button>
                                <button
                                  onClick={handleRenameCancel}
                                  className="p-0.5 rounded hover:bg-blender-error/20 text-blender-error"
                                >
                                  <X size={10} />
                                </button>
                              </div>
                            ) : (
                              <>
                                <p className="text-xs font-medium truncate">
                                  {session.titulo || 'Sin título'}
                                </p>
                                {session.modelo_llm && (
                                  <p className="text-[10px] text-blender-muted mt-0.5 truncate">
                                    {session.modelo_llm}
                                  </p>
                                )}
                              </>
                            )}
                          </div>
                          {renamingId !== session.id && (
                            <div className="flex items-center gap-0.5 flex-shrink-0">
                              <span className="text-[10px] text-blender-muted flex items-center gap-0.5">
                                <Clock size={8} />
                                {formatRelativeDate(session.fecha_actualizacion)}
                              </span>
                              <button
                                onClick={(e) => handleRenameStart(e, session)}
                                className="p-0.5 rounded opacity-0 group-hover:opacity-100 hover:bg-blender-hover transition-all"
                                title="Renombrar"
                              >
                                <Pencil size={10} />
                              </button>
                              <button
                                onClick={(e) => handleDelete(e, session.id)}
                                className="p-0.5 rounded opacity-0 group-hover:opacity-100 hover:bg-blender-error/20 hover:text-blender-error transition-all"
                                title="Eliminar"
                              >
                                <Trash2 size={10} />
                              </button>
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
