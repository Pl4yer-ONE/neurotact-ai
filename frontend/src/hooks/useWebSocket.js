import { useState, useEffect, useRef } from 'react'

export function useWebSocket(url) {
  const [messages, setMessages] = useState([])
  const [isConnected, setIsConnected] = useState(false)
  const ws = useRef(null)
  const reconnectTimer = useRef(null)

  useEffect(() => {
    function connect() {
      try {
        ws.current = new WebSocket(url)

        ws.current.onopen = () => {
          setIsConnected(true)
          console.log('WebSocket connected:', url)
        }

        ws.current.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data)
            setMessages(prev => [data, ...prev].slice(0, 50))
          } catch (e) {
            console.warn('WS parse error:', e)
          }
        }

        ws.current.onclose = () => {
          setIsConnected(false)
          // Auto-reconnect after 3 seconds
          reconnectTimer.current = setTimeout(connect, 3000)
        }

        ws.current.onerror = () => {
          setIsConnected(false)
        }
      } catch (e) {
        console.warn('WebSocket connection failed:', e)
        reconnectTimer.current = setTimeout(connect, 5000)
      }
    }

    connect()

    return () => {
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
      if (ws.current) ws.current.close()
    }
  }, [url])

  const send = (data) => {
    if (ws.current && ws.current.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify(data))
    }
  }

  return { messages, isConnected, send }
}

export function useCoachingAlerts() {
  const { messages, isConnected, send } = useWebSocket(
    `ws://${window.location.hostname}:8000/ws/coaching`
  )

  const alerts = messages
    .filter(m => m.type === 'alerts')
    .flatMap(m => m.data || [])
    .slice(0, 10)

  return { alerts, isConnected, resetCooldowns: () => send({ type: 'reset_cooldowns' }) }
}

export function useApi(endpoint, options = {}) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!endpoint) {
      setLoading(false)
      return
    }

    let cancelled = false

    async function fetchData() {
      setLoading(true)
      try {
        const res = await fetch(endpoint, options)
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        const json = await res.json()
        if (!cancelled) {
          setData(json)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) setError(err.message)
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    fetchData()

    return () => { cancelled = true }
  }, [endpoint])

  return { data, loading, error, refetch: () => setData(null) }
}
