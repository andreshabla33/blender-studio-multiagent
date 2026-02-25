import { useEffect, useState } from 'react'
import { CheckCircle, AlertTriangle, Info, X, XCircle } from 'lucide-react'

export interface ToastItem {
  id: string
  type: 'success' | 'error' | 'warning' | 'info'
  message: string
  duration?: number
}

interface ToastProps {
  toasts: ToastItem[]
  onDismiss: (id: string) => void
}

const ICONS = {
  success: CheckCircle,
  error: XCircle,
  warning: AlertTriangle,
  info: Info,
}

const COLORS = {
  success: 'border-blender-success/40 bg-blender-success/10 text-blender-success',
  error: 'border-blender-error/40 bg-blender-error/10 text-blender-error',
  warning: 'border-blender-warning/40 bg-blender-warning/10 text-blender-warning',
  info: 'border-blender-accent/40 bg-blender-accent/10 text-blender-accent',
}

function ToastEntry({ toast, onDismiss }: { toast: ToastItem; onDismiss: (id: string) => void }) {
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    requestAnimationFrame(() => setVisible(true))
    const timer = setTimeout(() => {
      setVisible(false)
      setTimeout(() => onDismiss(toast.id), 200)
    }, toast.duration ?? 3000)
    return () => clearTimeout(timer)
  }, [toast, onDismiss])

  const Icon = ICONS[toast.type]

  return (
    <div
      className={`flex items-center gap-2.5 px-3.5 py-2.5 rounded-lg border shadow-lg backdrop-blur-sm transition-all duration-200 ${COLORS[toast.type]} ${
        visible ? 'opacity-100 translate-x-0' : 'opacity-0 translate-x-4'
      }`}
    >
      <Icon size={15} className="flex-shrink-0" />
      <p className="text-xs text-blender-text flex-1 min-w-0">{toast.message}</p>
      <button
        onClick={() => onDismiss(toast.id)}
        className="p-0.5 text-blender-muted hover:text-blender-text flex-shrink-0"
      >
        <X size={12} />
      </button>
    </div>
  )
}

export default function ToastContainer({ toasts, onDismiss }: ToastProps) {
  if (toasts.length === 0) return null

  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 w-80">
      {toasts.map((t) => (
        <ToastEntry key={t.id} toast={t} onDismiss={onDismiss} />
      ))}
    </div>
  )
}
