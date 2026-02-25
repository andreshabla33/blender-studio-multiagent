import { useState, useRef, useCallback, useEffect } from 'react'
import { Camera, RefreshCw, ZoomIn, ZoomOut, Maximize2, ScanEye } from 'lucide-react'

interface ViewportPanelProps {
  screenshot: string | null
  onRefresh: () => void
  isLoading: boolean
  onVerify?: () => void
  onUndo?: () => void
  onRedo?: () => void
  onFrameAll?: () => void
}

export default function ViewportPanel({ screenshot, onRefresh, isLoading, onVerify, onUndo, onRedo, onFrameAll }: ViewportPanelProps) {
  const [zoom, setZoom] = useState(100)
  const containerRef = useRef<HTMLDivElement>(null)

  const handleZoomIn = useCallback(() => setZoom((z) => Math.min(300, z + 25)), [])
  const handleZoomOut = useCallback(() => setZoom((z) => Math.max(25, z - 25)), [])
  const handleFit = useCallback(() => setZoom(100), [])

  // Mouse wheel zoom inside viewport
  const handleWheel = useCallback((e: React.WheelEvent) => {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault()
      setZoom((z) => Math.min(300, Math.max(25, z + (e.deltaY < 0 ? 10 : -10))))
    }
  }, [])

  // Reset zoom to fit when a new screenshot arrives
  useEffect(() => {
    if (screenshot) setZoom(100)
  }, [screenshot])

  return (
    <div className="flex flex-col h-full bg-blender-bg">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-1.5 border-b border-blender-border flex-shrink-0">
        <div className="flex items-center gap-2">
          <Camera size={14} className="text-blender-muted" />
          <h2 className="text-xs font-semibold text-blender-text">Viewport 3D</h2>
        </div>
        <div className="flex items-center gap-0.5">
          <button
            onClick={handleZoomOut}
            className="p-1 rounded hover:bg-blender-hover text-blender-muted hover:text-blender-text transition-colors"
            title="Zoom out"
          >
            <ZoomOut size={13} />
          </button>
          <span className="text-[10px] text-blender-muted w-9 text-center tabular-nums">{zoom}%</span>
          <button
            onClick={handleZoomIn}
            className="p-1 rounded hover:bg-blender-hover text-blender-muted hover:text-blender-text transition-colors"
            title="Zoom in"
          >
            <ZoomIn size={13} />
          </button>
          <button
            onClick={handleFit}
            className="p-1 rounded hover:bg-blender-hover text-blender-muted hover:text-blender-text transition-colors"
            title="Ajustar a ventana"
          >
            <Maximize2 size={13} />
          </button>
          <div className="w-px h-3.5 bg-blender-border mx-0.5" />
          {onVerify && (
            <button
              onClick={onVerify}
              disabled={!screenshot}
              className="p-1 rounded hover:bg-blender-hover text-blender-accent hover:text-blender-accent/80 transition-colors disabled:opacity-30"
              title="Verificar escena con IA"
            >
              <ScanEye size={13} />
            </button>
          )}
          <button
            onClick={onRefresh}
            disabled={isLoading}
            className="p-1 rounded hover:bg-blender-hover text-blender-muted hover:text-blender-text transition-colors disabled:opacity-30"
            title="Actualizar screenshot (Ctrl+S)"
          >
            <RefreshCw size={13} className={isLoading ? 'animate-spin' : ''} />
          </button>
        </div>
      </div>

      {/* Viewport — contained, scrollable when zoomed, no layout break */}
      <div
        ref={containerRef}
        className="flex-1 relative overflow-hidden bg-[#171717]"
        onWheel={handleWheel}
      >
        {screenshot ? (
          <div
            className="absolute inset-0 overflow-auto"
            style={{ scrollbarGutter: 'stable' }}
          >
            <div
              className="min-h-full min-w-full flex items-center justify-center"
              style={{
                padding: zoom > 100 ? '16px' : '8px',
              }}
            >
              <img
                src={`data:image/png;base64,${screenshot}`}
                alt="Blender Viewport"
                draggable={false}
                className="rounded shadow-lg transition-all duration-200 ease-out select-none"
                style={{
                  width: `${zoom}%`,
                  maxWidth: zoom <= 100 ? '100%' : 'none',
                  maxHeight: zoom <= 100 ? '100%' : 'none',
                  objectFit: 'contain',
                }}
              />
            </div>
          </div>
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 text-blender-muted">
            <Camera size={40} className="opacity-20" />
            <p className="text-xs">Sin screenshot</p>
            <button
              onClick={onRefresh}
              className="text-[11px] bg-blender-surface hover:bg-blender-hover px-3 py-1.5 rounded-lg transition-colors"
            >
              Capturar viewport
            </button>
          </div>
        )}

        {/* Loading overlay */}
        {isLoading && (
          <div className="absolute inset-0 bg-black/40 flex items-center justify-center backdrop-blur-[2px] z-10">
            <div className="flex items-center gap-2 bg-blender-surface/90 px-3 py-2 rounded-lg">
              <RefreshCw size={14} className="animate-spin text-blender-accent" />
              <span className="text-xs text-blender-text">Capturando...</span>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
