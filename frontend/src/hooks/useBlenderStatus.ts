import { useCallback, useEffect, useState } from 'react'

interface BlenderStatus {
  connected: boolean
  blender_version?: string
  objects_count?: number
  error?: string
}

export function useBlenderStatus(pollInterval = 5000) {
  const [status, setStatus] = useState<BlenderStatus>({ connected: false })
  const [loading, setLoading] = useState(true)

  const check = useCallback(async () => {
    try {
      const res = await fetch('/api/blender/status')
      const data = await res.json()
      setStatus(data)
    } catch {
      setStatus({ connected: false, error: 'Backend no disponible' })
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    check()
    const interval = setInterval(check, pollInterval)
    return () => clearInterval(interval)
  }, [check, pollInterval])

  return { ...status, loading, refresh: check }
}
