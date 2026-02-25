import { useCallback, useEffect, useRef, useState } from 'react'

export interface WSMessage {
  type: string
  [key: string]: unknown
}

interface UseWebSocketOptions {
  url: string
  onMessage?: (msg: WSMessage) => void
  reconnectInterval?: number
}

export function useWebSocket({ url, onMessage, reconnectInterval = 3000 }: UseWebSocketOptions) {
  const [connected, setConnected] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const onMessageRef = useRef(onMessage)
  onMessageRef.current = onMessage

  const connect = useCallback(() => {
    // Evitar conexiones duplicadas
    if (wsRef.current?.readyState === WebSocket.OPEN || wsRef.current?.readyState === WebSocket.CONNECTING) return

    console.log(`[WS] Conectando a: ${url}`)
    const ws = new WebSocket(url)
    wsRef.current = ws

    ws.onopen = () => {
      console.log('[WS] ✅ Conectado')
      setConnected(true)
    }

    ws.onclose = (event) => {
      console.log(`[WS] ❌ Desconectado (code=${event.code}, reason=${event.reason})`)
      setConnected(false)
      wsRef.current = null
      reconnectTimer.current = setTimeout(connect, reconnectInterval)
    }

    ws.onerror = () => {
      // onclose se dispara automáticamente después de onerror
    }

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data) as WSMessage
        onMessageRef.current?.(msg)
      } catch {
        // ignore malformed messages
      }
    }
  }, [url, reconnectInterval])

  const send = useCallback((msg: WSMessage) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(msg))
    }
  }, [])

  const sendChat = useCallback((message: string, mode: 'direct' | 'autonomous' = 'direct', sessionId?: number | null) => {
    send({ type: 'chat', message, mode, ...(sessionId ? { session_id: sessionId } : {}) })
  }, [send])

  const loadSession = useCallback((sessionId: number) => {
    send({ type: 'load_session', session_id: sessionId })
  }, [send])

  const newSession = useCallback(() => {
    send({ type: 'new_session' })
  }, [send])

  const requestScreenshot = useCallback(() => {
    send({ type: 'screenshot' })
  }, [send])

  const cancelPipeline = useCallback(() => {
    send({ type: 'cancel' })
  }, [send])

  const approvePlan = useCallback(() => {
    send({ type: 'approve_plan' })
  }, [send])

  useEffect(() => {
    connect()
    return () => {
      clearTimeout(reconnectTimer.current)
      wsRef.current?.close()
      wsRef.current = null
    }
  }, [connect])

  return { connected, send, sendChat, requestScreenshot, cancelPipeline, approvePlan, loadSession, newSession }
}
