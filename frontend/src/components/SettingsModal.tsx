import { useState, useEffect } from 'react'
import { X, Key, Eye, EyeOff, Check, Cpu, AlertCircle, DollarSign, Loader2, ShieldCheck } from 'lucide-react'
import { MODELS } from '../lib/models'

interface SettingsModalProps {
  open: boolean
  onClose: () => void
  currentModel?: string
  onModelChange?: (model: string) => void
}

interface KeysStatus {
  anthropic: boolean
  openai: boolean
  openrouter: boolean
  google: boolean
  ollama: boolean
  preferred_model: string
  fallback_model: string
}

export default function SettingsModal({ open, onClose, currentModel, onModelChange }: SettingsModalProps) {
  const [anthropicKey, setAnthropicKey] = useState('')
  const [openaiKey, setOpenaiKey] = useState('')
  const [openrouterKey, setOpenrouterKey] = useState('')
  const [googleKey, setGoogleKey] = useState('')
  const [ollamaUrl, setOllamaUrl] = useState('http://localhost:11434')
  const [showKeys, setShowKeys] = useState<Record<string, boolean>>({})
  const [keysStatus, setKeysStatus] = useState<KeysStatus | null>(null)
  const [preferred, setPreferred] = useState(currentModel || 'gemini/gemini-3-pro-preview')
  const [fallback, setFallback] = useState('claude-sonnet-4-20250514')
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [validating, setValidating] = useState<string | null>(null)
  const [validationResults, setValidationResults] = useState<Record<string, boolean | null>>({})
  const [costData, setCostData] = useState<{ total_tokens: number; total_cost_usd: number; total_calls: number } | null>(null)

  useEffect(() => {
    if (currentModel) setPreferred(currentModel)
  }, [currentModel])

  useEffect(() => {
    if (open) {
      fetch('/api/settings/keys')
        .then((r) => r.json())
        .then((data: KeysStatus) => {
          setKeysStatus(data)
          setPreferred(data.preferred_model)
          setFallback(data.fallback_model)
        })
        .catch(() => {})
      fetch('/api/settings/cost')
        .then((r) => r.json())
        .then(setCostData)
        .catch(() => {})
    }
  }, [open])

  const validateKey = async (provider: string) => {
    setValidating(provider)
    try {
      const res = await fetch(`/api/settings/keys/validate?provider=${provider}`, { method: 'POST' })
      const data = await res.json()
      setValidationResults((prev) => ({ ...prev, [provider]: data.valid }))
    } catch {
      setValidationResults((prev) => ({ ...prev, [provider]: false }))
    } finally {
      setValidating(null)
    }
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      // Guardar API keys
      const keysPayload: Record<string, string | null> = {}
      if (anthropicKey) keysPayload.anthropic = anthropicKey
      if (openaiKey) keysPayload.openai = openaiKey
      if (openrouterKey) keysPayload.openrouter = openrouterKey
      if (googleKey) keysPayload.google = googleKey
      if (ollamaUrl) keysPayload.ollama_url = ollamaUrl

      if (Object.keys(keysPayload).length > 0) {
        await fetch('/api/settings/keys', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(keysPayload),
        })
      }

      // Guardar modelo
      await fetch('/api/settings/model', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ preferred, fallback }),
      })

      setSaved(true)
      setTimeout(() => setSaved(false), 2000)

      // Sincronizar modelo con App (bidireccional)
      if (onModelChange) onModelChange(preferred)

      // Refresh status
      const res = await fetch('/api/settings/keys')
      setKeysStatus(await res.json())
    } finally {
      setSaving(false)
    }
  }

  if (!open) return null

  const toggleShow = (key: string) =>
    setShowKeys((prev) => ({ ...prev, [key]: !prev[key] }))

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
      <div className="bg-blender-surface border border-blender-border rounded-xl w-full max-w-lg max-h-[85vh] overflow-y-auto shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-blender-border">
          <h2 className="text-base font-semibold text-blender-text">Configuración</h2>
          <button
            onClick={onClose}
            className="p-1 rounded hover:bg-blender-hover text-blender-muted hover:text-blender-text transition-colors"
          >
            <X size={18} />
          </button>
        </div>

        <div className="px-5 py-4 space-y-5">
          {/* API Keys */}
          <div>
            <div className="flex items-center gap-2 mb-3">
              <Key size={14} className="text-blender-accent" />
              <h3 className="text-sm font-semibold text-blender-text">API Keys (BYOK)</h3>
            </div>
            <p className="text-[11px] text-blender-muted mb-3">
              Las keys se guardan solo en memoria del servidor. No se persisten en disco.
            </p>

            {/* Anthropic */}
            <div className="space-y-2.5">
              <div>
                <label className="text-xs text-blender-muted mb-1 flex items-center gap-1.5">
                  Anthropic (Claude)
                  {keysStatus?.anthropic && <Check size={12} className="text-blender-success" />}
                </label>
                <div className="flex gap-1.5">
                  <input
                    type={showKeys.anthropic ? 'text' : 'password'}
                    value={anthropicKey}
                    onChange={(e) => setAnthropicKey(e.target.value)}
                    placeholder={keysStatus?.anthropic ? '••••••• (configurada)' : 'sk-ant-api03-...'}
                    autoComplete="new-password"
                    data-1p-ignore
                    className="flex-1 bg-blender-bg border border-blender-border rounded px-2.5 py-1.5 text-xs text-blender-text placeholder-blender-muted/50 focus:outline-none focus:border-blender-accent"
                  />
                  <button onClick={() => toggleShow('anthropic')} className="p-1.5 text-blender-muted hover:text-blender-text">
                    {showKeys.anthropic ? <EyeOff size={14} /> : <Eye size={14} />}
                  </button>
                </div>
              </div>

              {/* OpenRouter */}
              <div>
                <label className="text-xs text-blender-muted mb-1 flex items-center gap-1.5">
                  OpenRouter (Multi-modelo)
                  {keysStatus?.openrouter && <Check size={12} className="text-blender-success" />}
                </label>
                <div className="flex gap-1.5">
                  <input
                    type={showKeys.openrouter ? 'text' : 'password'}
                    value={openrouterKey}
                    onChange={(e) => setOpenrouterKey(e.target.value)}
                    placeholder={keysStatus?.openrouter ? '••••••• (configurada)' : 'sk-or-v1-...'}
                    autoComplete="new-password"
                    data-1p-ignore
                    className="flex-1 bg-blender-bg border border-blender-border rounded px-2.5 py-1.5 text-xs text-blender-text placeholder-blender-muted/50 focus:outline-none focus:border-blender-accent"
                  />
                  <button onClick={() => toggleShow('openrouter')} className="p-1.5 text-blender-muted hover:text-blender-text">
                    {showKeys.openrouter ? <EyeOff size={14} /> : <Eye size={14} />}
                  </button>
                </div>
              </div>

              {/* OpenAI */}
              <div>
                <label className="text-xs text-blender-muted mb-1 flex items-center gap-1.5">
                  OpenAI (GPT)
                  {keysStatus?.openai && <Check size={12} className="text-blender-success" />}
                </label>
                <div className="flex gap-1.5">
                  <input
                    type={showKeys.openai ? 'text' : 'password'}
                    value={openaiKey}
                    onChange={(e) => setOpenaiKey(e.target.value)}
                    placeholder={keysStatus?.openai ? '••••••• (configurada)' : 'sk-proj-...'}
                    autoComplete="new-password"
                    data-1p-ignore
                    className="flex-1 bg-blender-bg border border-blender-border rounded px-2.5 py-1.5 text-xs text-blender-text placeholder-blender-muted/50 focus:outline-none focus:border-blender-accent"
                  />
                  <button onClick={() => toggleShow('openai')} className="p-1.5 text-blender-muted hover:text-blender-text">
                    {showKeys.openai ? <EyeOff size={14} /> : <Eye size={14} />}
                  </button>
                </div>
              </div>

              {/* Google */}
              <div>
                <label className="text-xs text-blender-muted mb-1 flex items-center gap-1.5">
                  Google (Gemini)
                  {keysStatus?.google && <Check size={12} className="text-blender-success" />}
                </label>
                <div className="flex gap-1.5">
                  <input
                    type={showKeys.google ? 'text' : 'password'}
                    value={googleKey}
                    onChange={(e) => setGoogleKey(e.target.value)}
                    placeholder={keysStatus?.google ? '••••••• (configurada)' : 'AIza...'}
                    autoComplete="new-password"
                    data-1p-ignore
                    className="flex-1 bg-blender-bg border border-blender-border rounded px-2.5 py-1.5 text-xs text-blender-text placeholder-blender-muted/50 focus:outline-none focus:border-blender-accent"
                  />
                  <button onClick={() => toggleShow('google')} className="p-1.5 text-blender-muted hover:text-blender-text">
                    {showKeys.google ? <EyeOff size={14} /> : <Eye size={14} />}
                  </button>
                </div>
              </div>

              {/* Ollama */}
              <div>
                <label className="text-xs text-blender-muted mb-1 flex items-center gap-1.5">
                  Ollama (Local)
                  {keysStatus?.ollama && <Check size={12} className="text-blender-success" />}
                </label>
                <input
                  type="text"
                  value={ollamaUrl}
                  onChange={(e) => setOllamaUrl(e.target.value)}
                  placeholder="http://localhost:11434"
                  className="w-full bg-blender-bg border border-blender-border rounded px-2.5 py-1.5 text-xs text-blender-text placeholder-blender-muted/50 focus:outline-none focus:border-blender-accent"
                />
              </div>
            </div>
          </div>

          {/* Model Selection */}
          <div>
            <div className="flex items-center gap-2 mb-3">
              <Cpu size={14} className="text-blender-accent" />
              <h3 className="text-sm font-semibold text-blender-text">Modelo LLM</h3>
            </div>

            <div className="space-y-2.5">
              <div>
                <label className="text-xs text-blender-muted mb-1 block">Modelo preferido</label>
                <select
                  value={preferred}
                  onChange={(e) => setPreferred(e.target.value)}
                  className="w-full bg-blender-bg border border-blender-border rounded px-2.5 py-1.5 text-xs text-blender-text focus:outline-none focus:border-blender-accent"
                >
                  {MODELS.map((m) => (
                    <option key={m.value} value={m.value}>{m.label}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-xs text-blender-muted mb-1 block">Modelo fallback</label>
                <select
                  value={fallback}
                  onChange={(e) => setFallback(e.target.value)}
                  className="w-full bg-blender-bg border border-blender-border rounded px-2.5 py-1.5 text-xs text-blender-text focus:outline-none focus:border-blender-accent"
                >
                  {MODELS.map((m) => (
                    <option key={m.value} value={m.value}>{m.label}</option>
                  ))}
                </select>
              </div>
            </div>
          </div>

          {/* Key Validation */}
          {keysStatus && (keysStatus.anthropic || keysStatus.openai || keysStatus.openrouter || keysStatus.google) && (
            <div>
              <div className="flex items-center gap-2 mb-3">
                <ShieldCheck size={14} className="text-blender-accent" />
                <h3 className="text-sm font-semibold text-blender-text">Validar Keys</h3>
              </div>
              <div className="flex gap-2">
                {(['openrouter', 'anthropic', 'openai', 'google'] as const).map((p) => (
                  keysStatus[p] && (
                    <button
                      key={p}
                      onClick={() => validateKey(p)}
                      disabled={validating === p}
                      className="flex items-center gap-1.5 px-2.5 py-1 text-[11px] bg-blender-bg border border-blender-border rounded hover:bg-blender-hover transition-colors disabled:opacity-50"
                    >
                      {validating === p ? (
                        <Loader2 size={10} className="animate-spin" />
                      ) : validationResults[p] === true ? (
                        <Check size={10} className="text-blender-success" />
                      ) : validationResults[p] === false ? (
                        <X size={10} className="text-blender-error" />
                      ) : null}
                      {p}
                    </button>
                  )
                ))}
              </div>
            </div>
          )}

          {/* Cost Tracking */}
          {costData && costData.total_calls > 0 && (
            <div>
              <div className="flex items-center gap-2 mb-2">
                <DollarSign size={14} className="text-blender-accent" />
                <h3 className="text-sm font-semibold text-blender-text">Costos de Sesión</h3>
              </div>
              <div className="grid grid-cols-3 gap-2">
                <div className="bg-blender-bg rounded px-2.5 py-2 text-center">
                  <p className="text-lg font-bold text-blender-text">${costData.total_cost_usd.toFixed(4)}</p>
                  <p className="text-[10px] text-blender-muted">Costo total</p>
                </div>
                <div className="bg-blender-bg rounded px-2.5 py-2 text-center">
                  <p className="text-lg font-bold text-blender-text">{(costData.total_tokens / 1000).toFixed(1)}k</p>
                  <p className="text-[10px] text-blender-muted">Tokens</p>
                </div>
                <div className="bg-blender-bg rounded px-2.5 py-2 text-center">
                  <p className="text-lg font-bold text-blender-text">{costData.total_calls}</p>
                  <p className="text-[10px] text-blender-muted">Llamadas</p>
                </div>
              </div>
            </div>
          )}

          {/* Info */}
          <div className="flex items-start gap-2 bg-blender-accent/10 rounded-lg px-3 py-2.5">
            <AlertCircle size={14} className="text-blender-accent mt-0.5 flex-shrink-0" />
            <p className="text-[11px] text-blender-muted">
              El modo Multi-Agent requiere al menos una API key configurada.
              Las keys se guardan solo en memoria del servidor (no se persisten en disco).
            </p>
          </div>
        </div>

        {/* Footer */}
        <div className="flex justify-end gap-2 px-5 py-3 border-t border-blender-border">
          <button
            onClick={onClose}
            className="px-3 py-1.5 text-xs text-blender-muted hover:text-blender-text rounded transition-colors"
          >
            Cancelar
          </button>
          <button
            onClick={handleSave}
            disabled={saving}
            className="px-4 py-1.5 text-xs bg-blender-accent hover:bg-blender-accent/80 text-white rounded transition-colors disabled:opacity-50 flex items-center gap-1.5"
          >
            {saved ? <><Check size={12} /> Guardado</> : saving ? 'Guardando...' : 'Guardar'}
          </button>
        </div>
      </div>
    </div>
  )
}
