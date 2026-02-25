import { useState, useRef, useEffect } from 'react'
import { ChevronDown, Sparkles, Zap, Globe, Cpu, HardDrive } from 'lucide-react'
import { MODELS, PROVIDER_COLORS, PROVIDER_LABELS, getModelShort, type ModelOption } from '../lib/models'

interface ModelSelectorProps {
  value: string
  onChange: (model: string) => void
  disabled?: boolean
}

const PROVIDER_ICONS: Record<string, React.ReactNode> = {
  google: <Sparkles size={11} />,
  anthropic: <Zap size={11} />,
  openai: <Cpu size={11} />,
  openrouter: <Globe size={11} />,
  ollama: <HardDrive size={11} />,
}

function groupByProvider(models: ModelOption[]) {
  const groups: Record<string, ModelOption[]> = {}
  for (const m of models) {
    if (!groups[m.provider]) groups[m.provider] = []
    groups[m.provider].push(m)
  }
  return groups
}

export default function ModelSelector({ value, onChange, disabled }: ModelSelectorProps) {
  const [open, setOpen] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const handler = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [open])

  useEffect(() => {
    if (!open) return
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('keydown', handler)
    return () => document.removeEventListener('keydown', handler)
  }, [open])

  const shortName = getModelShort(value)
  const currentModel = MODELS.find((m) => m.value === value)
  const providerColor = currentModel ? PROVIDER_COLORS[currentModel.provider] : 'text-blender-muted'
  const grouped = groupByProvider(MODELS)
  const providerOrder = ['google', 'anthropic', 'openai', 'openrouter', 'ollama']

  return (
    <div ref={containerRef} className="relative">
      {/* Pill trigger */}
      <button
        type="button"
        onClick={() => !disabled && setOpen(!open)}
        disabled={disabled}
        className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium border transition-all cursor-pointer
          ${open
            ? 'bg-blender-accent/15 border-blender-accent/40 text-blender-text'
            : 'bg-blender-surface border-blender-border text-blender-muted hover:text-blender-text hover:border-blender-accent/30'
          }
          ${disabled ? 'opacity-40 cursor-not-allowed' : ''}
        `}
      >
        <span className={providerColor}>
          {PROVIDER_ICONS[currentModel?.provider ?? 'openrouter']}
        </span>
        <span className="max-w-[120px] truncate">{shortName}</span>
        <ChevronDown size={10} className={`transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>

      {/* Dropdown */}
      {open && (
        <div className="absolute bottom-full left-0 mb-1.5 w-72 max-h-80 overflow-y-auto bg-blender-surface border border-blender-border rounded-xl shadow-2xl z-50 py-1">
          {providerOrder.map((provider) => {
            const group = grouped[provider]
            if (!group) return null
            return (
              <div key={provider}>
                <div className="flex items-center gap-1.5 px-3 pt-2.5 pb-1">
                  <span className={PROVIDER_COLORS[provider]}>
                    {PROVIDER_ICONS[provider]}
                  </span>
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-blender-muted">
                    {PROVIDER_LABELS[provider]}
                  </span>
                </div>
                {group.map((model) => {
                  const isActive = model.value === value
                  return (
                    <button
                      key={model.value}
                      onClick={() => {
                        onChange(model.value)
                        setOpen(false)
                      }}
                      className={`w-full text-left px-3 py-1.5 text-xs transition-colors flex items-center gap-2
                        ${isActive
                          ? 'bg-blender-accent/15 text-blender-text font-medium'
                          : 'text-blender-muted hover:bg-blender-hover hover:text-blender-text'
                        }
                      `}
                    >
                      <span className="flex-1 truncate">{model.label}</span>
                      {isActive && (
                        <span className="w-1.5 h-1.5 rounded-full bg-blender-accent flex-shrink-0" />
                      )}
                    </button>
                  )
                })}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
