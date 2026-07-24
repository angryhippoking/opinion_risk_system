import { useEffect, useRef, useCallback } from 'react'
import type { WsMessage } from '../types'

type MessageHandler = (msg: WsMessage) => void

export function useWebSocket(onMessage?: MessageHandler) {
  const wsRef = useRef<WebSocket | null>(null)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout>>()
  const handlerRef = useRef<MessageHandler | undefined>(onMessage)
  handlerRef.current = onMessage

  const connect = useCallback(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const wsUrl = `${protocol}//${window.location.host}/ws`

    const ws = new WebSocket(wsUrl)
    wsRef.current = ws

    ws.onopen = () => {
      console.log('[WebSocket] Connected')
    }

    ws.onmessage = (event) => {
      try {
        const msg: WsMessage = JSON.parse(event.data)
        handlerRef.current?.(msg)
      } catch {
        console.warn('[WebSocket] Failed to parse message:', event.data)
      }
    }

    ws.onclose = () => {
      console.log('[WebSocket] Disconnected, reconnecting in 5s...')
      reconnectTimer.current = setTimeout(connect, 5000)
    }

    ws.onerror = (err) => {
      console.error('[WebSocket] Error:', err)
      ws.close()
    }
  }, [])

  useEffect(() => {
    connect()
    return () => {
      clearTimeout(reconnectTimer.current)
      wsRef.current?.close()
    }
  }, [connect])

  const send = useCallback((data: unknown) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data))
    }
  }, [])

  return { send }
}
