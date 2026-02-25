import { useState } from 'react'
import { X, ChevronLeft, ChevronRight, Download, Trash2, Images } from 'lucide-react'

export interface ScreenshotEntry {
  id: string
  image_base64: string
  timestamp: Date
  label?: string
}

interface ScreenshotGalleryProps {
  screenshots: ScreenshotEntry[]
  onClear: () => void
  open: boolean
  onClose: () => void
}

export default function ScreenshotGallery({ screenshots, onClear, open, onClose }: ScreenshotGalleryProps) {
  const [selectedIndex, setSelectedIndex] = useState(0)

  if (!open) return null

  const current = screenshots[selectedIndex]

  const handleDownload = () => {
    if (!current) return
    const link = document.createElement('a')
    link.href = `data:image/png;base64,${current.image_base64}`
    link.download = `blender-screenshot-${current.id}.png`
    link.click()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">
      <div className="bg-blender-surface border border-blender-border rounded-xl w-full max-w-3xl max-h-[85vh] flex flex-col shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3 border-b border-blender-border">
          <div className="flex items-center gap-2">
            <Images size={16} className="text-blender-accent" />
            <h2 className="text-sm font-semibold text-blender-text">
              Galería de Screenshots ({screenshots.length})
            </h2>
          </div>
          <div className="flex items-center gap-2">
            {screenshots.length > 0 && (
              <button
                onClick={onClear}
                className="flex items-center gap-1 px-2 py-1 text-[11px] text-blender-muted hover:text-blender-error rounded transition-colors"
              >
                <Trash2 size={11} />
                Limpiar
              </button>
            )}
            <button
              onClick={onClose}
              className="p-1 rounded hover:bg-blender-hover text-blender-muted hover:text-blender-text"
            >
              <X size={16} />
            </button>
          </div>
        </div>

        {screenshots.length === 0 ? (
          <div className="flex-1 flex items-center justify-center py-16 text-blender-muted">
            <p className="text-sm">Sin screenshots capturados</p>
          </div>
        ) : (
          <>
            {/* Main image */}
            <div className="flex-1 flex items-center justify-center p-4 bg-[#171717] relative min-h-0">
              {current && (
                <img
                  src={`data:image/png;base64,${current.image_base64}`}
                  alt={current.label || `Screenshot ${selectedIndex + 1}`}
                  className="max-w-full max-h-[50vh] object-contain rounded"
                />
              )}

              {/* Nav arrows */}
              {screenshots.length > 1 && (
                <>
                  <button
                    onClick={() => setSelectedIndex(Math.max(0, selectedIndex - 1))}
                    disabled={selectedIndex === 0}
                    className="absolute left-2 top-1/2 -translate-y-1/2 p-1.5 bg-black/50 rounded-full text-white hover:bg-black/70 disabled:opacity-20"
                  >
                    <ChevronLeft size={18} />
                  </button>
                  <button
                    onClick={() => setSelectedIndex(Math.min(screenshots.length - 1, selectedIndex + 1))}
                    disabled={selectedIndex === screenshots.length - 1}
                    className="absolute right-2 top-1/2 -translate-y-1/2 p-1.5 bg-black/50 rounded-full text-white hover:bg-black/70 disabled:opacity-20"
                  >
                    <ChevronRight size={18} />
                  </button>
                </>
              )}
            </div>

            {/* Footer info + download */}
            <div className="flex items-center justify-between px-5 py-2.5 border-t border-blender-border">
              <div className="text-[11px] text-blender-muted">
                {selectedIndex + 1} / {screenshots.length}
                {current && (
                  <span className="ml-2">
                    {current.timestamp.toLocaleTimeString()}
                    {current.label && ` — ${current.label}`}
                  </span>
                )}
              </div>
              <button
                onClick={handleDownload}
                className="flex items-center gap-1.5 px-2.5 py-1 text-[11px] bg-blender-accent/20 text-blender-accent rounded hover:bg-blender-accent/30 transition-colors"
              >
                <Download size={11} />
                Descargar
              </button>
            </div>

            {/* Thumbnails */}
            {screenshots.length > 1 && (
              <div className="flex gap-1.5 px-4 py-2 border-t border-blender-border overflow-x-auto">
                {screenshots.map((s, i) => (
                  <button
                    key={s.id}
                    onClick={() => setSelectedIndex(i)}
                    className={`flex-shrink-0 w-14 h-10 rounded overflow-hidden border-2 transition-colors ${
                      i === selectedIndex ? 'border-blender-accent' : 'border-transparent hover:border-blender-border'
                    }`}
                  >
                    <img
                      src={`data:image/png;base64,${s.image_base64}`}
                      alt={`Thumb ${i + 1}`}
                      className="w-full h-full object-cover"
                    />
                  </button>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
