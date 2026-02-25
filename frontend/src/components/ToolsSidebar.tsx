import { useState, useEffect } from 'react'
import {
  Box, Layout, Settings, Wifi, WifiOff,
  ChevronDown, ChevronRight, Play
} from 'lucide-react'

interface ToolsSidebarProps {
  blenderConnected: boolean
  blenderVersion?: string
  objectsCount?: number
  onOpenSettings: () => void
}

interface Template {
  name: string
  description: string
  category: string
}

export default function ToolsSidebar({
  blenderConnected,
  blenderVersion,
  objectsCount,
  onOpenSettings,
}: ToolsSidebarProps) {
  const [templates, setTemplates] = useState<Template[]>([])
  const [expandedSections, setExpandedSections] = useState<Record<string, boolean>>({
    quick: true,
    templates: false,
  })
  const [loadingAction, setLoadingAction] = useState<string | null>(null)

  useEffect(() => {
    fetch('/api/templates')
      .then((r) => r.json())
      .then(setTemplates)
      .catch(() => {})
  }, [])

  const toggleSection = (key: string) => {
    setExpandedSections((prev) => ({ ...prev, [key]: !prev[key] }))
  }

  const createObject = async (type: string) => {
    setLoadingAction(type)
    try {
      await fetch('/api/blender/create-object', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ obj_type: type }),
      })
    } finally {
      setLoadingAction(null)
    }
  }

  const applyTemplate = async (name: string) => {
    setLoadingAction(name)
    try {
      await fetch(`/api/templates/${name}/apply`, { method: 'POST' })
    } finally {
      setLoadingAction(null)
    }
  }

  const primitives = [
    { type: 'cube', label: 'Cubo' },
    { type: 'sphere', label: 'Esfera' },
    { type: 'cylinder', label: 'Cilindro' },
    { type: 'plane', label: 'Plano' },
    { type: 'cone', label: 'Cono' },
    { type: 'torus', label: 'Torus' },
    { type: 'monkey', label: 'Monkey' },
  ]

  return (
    <div className="flex flex-col h-full bg-blender-bg w-56 flex-shrink-0">
      {/* Connection Status */}
      <div className="px-3 py-3 border-b border-blender-border">
        <div className="flex items-center gap-2">
          {blenderConnected ? (
            <Wifi size={14} className="text-blender-success" />
          ) : (
            <WifiOff size={14} className="text-blender-error" />
          )}
          <div>
            <p className="text-xs font-medium text-blender-text">
              {blenderConnected ? 'Blender conectado' : 'Desconectado'}
            </p>
            {blenderConnected && (
              <p className="text-[10px] text-blender-muted">
                v{blenderVersion} · {objectsCount} objetos
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Tools */}
      <div className="flex-1 overflow-y-auto">
        {/* Quick Actions */}
        <div className="border-b border-blender-border">
          <button
            onClick={() => toggleSection('quick')}
            className="flex items-center gap-2 w-full px-3 py-2 text-xs font-semibold text-blender-text hover:bg-blender-hover transition-colors"
          >
            {expandedSections.quick ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
            <Box size={12} />
            Crear Objeto
          </button>
          {expandedSections.quick && (
            <div className="px-3 pb-2 grid grid-cols-2 gap-1">
              {primitives.map((p) => (
                <button
                  key={p.type}
                  onClick={() => createObject(p.type)}
                  disabled={!blenderConnected || loadingAction === p.type}
                  className="text-[11px] px-2 py-1.5 bg-blender-surface hover:bg-blender-hover rounded text-blender-text disabled:opacity-30 disabled:cursor-not-allowed transition-colors text-left"
                >
                  {p.label}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Templates */}
        <div className="border-b border-blender-border">
          <button
            onClick={() => toggleSection('templates')}
            className="flex items-center gap-2 w-full px-3 py-2 text-xs font-semibold text-blender-text hover:bg-blender-hover transition-colors"
          >
            {expandedSections.templates ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
            <Layout size={12} />
            Templates
          </button>
          {expandedSections.templates && (
            <div className="px-3 pb-2 space-y-1">
              {templates.map((t) => (
                <button
                  key={t.name}
                  onClick={() => applyTemplate(t.name)}
                  disabled={!blenderConnected || loadingAction === t.name}
                  className="flex items-center gap-2 w-full text-left text-[11px] px-2 py-1.5 bg-blender-surface hover:bg-blender-hover rounded text-blender-text disabled:opacity-30 transition-colors"
                >
                  <Play size={10} className="text-blender-accent flex-shrink-0" />
                  <div className="min-w-0">
                    <p className="truncate">{t.name.replace(/_/g, ' ')}</p>
                  </div>
                </button>
              ))}
              {templates.length === 0 && (
                <p className="text-[10px] text-blender-muted px-2">Sin templates</p>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Footer */}
      <div className="border-t border-blender-border px-3 py-2">
        <button
          onClick={onOpenSettings}
          className="flex items-center gap-2 w-full text-xs text-blender-muted hover:text-blender-text transition-colors py-1"
        >
          <Settings size={13} />
          Configuración
        </button>
      </div>
    </div>
  )
}
