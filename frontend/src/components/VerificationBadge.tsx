import { CheckCircle, AlertTriangle, X, Eye } from 'lucide-react'

interface VerificationData {
  passed: boolean
  confidence: number
  observations: string
  issues: string[]
  suggestion: string | null
  step?: number
}

interface VerificationBadgeProps {
  verification: VerificationData
  onDismiss: () => void
}

export default function VerificationBadge({ verification, onDismiss }: VerificationBadgeProps) {
  const { passed, confidence, observations, issues, suggestion } = verification
  const pct = Math.round(confidence * 100)

  return (
    <div
      className={`mx-3 mb-2 rounded-lg border px-3 py-2.5 text-xs ${
        passed
          ? 'bg-blender-success/10 border-blender-success/30'
          : 'bg-blender-warning/10 border-blender-warning/30'
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2 min-w-0">
          {passed ? (
            <CheckCircle size={14} className="text-blender-success mt-0.5 flex-shrink-0" />
          ) : (
            <AlertTriangle size={14} className="text-blender-warning mt-0.5 flex-shrink-0" />
          )}
          <div className="min-w-0">
            <div className="flex items-center gap-2 mb-0.5">
              <span className="font-medium text-blender-text">
                {passed ? 'Verificación OK' : 'Problemas detectados'}
              </span>
              <span className="text-blender-muted">
                {pct}% confianza
              </span>
              <Eye size={10} className="text-blender-muted" />
            </div>
            <p className="text-blender-muted truncate">{observations}</p>
            {issues.length > 0 && (
              <ul className="mt-1 space-y-0.5">
                {issues.map((issue, i) => (
                  <li key={i} className="text-blender-warning">• {issue}</li>
                ))}
              </ul>
            )}
            {suggestion && !passed && (
              <div className="mt-1.5 bg-black/20 rounded px-2 py-1">
                <span className="text-blender-muted">Sugerencia: </span>
                <code className="text-green-400">{suggestion}</code>
              </div>
            )}
          </div>
        </div>
        <button
          onClick={onDismiss}
          className="p-0.5 text-blender-muted hover:text-blender-text flex-shrink-0"
        >
          <X size={12} />
        </button>
      </div>
    </div>
  )
}
