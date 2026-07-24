import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { useEffect } from 'react'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import OpinionMonitor from './pages/OpinionMonitor'
import AlertCenter from './pages/AlertCenter'
import ReportView from './pages/ReportView'
import DataSources from './pages/DataSources'
import { useWebSocket } from './hooks/useWebSocket'
import { useDashboardStore, useAlertStore, useSourceStore } from './store'
import type { WsMessage, WsAlertData, WsSourceStatusData } from './types'

function WebSocketHandler() {
  const applyWsUpdate = useDashboardStore((s) => s.applyWsUpdate)
  const prependAlert = useAlertStore((s) => s.prependAlert)
  const updateSourceStatus = useSourceStore((s) => s.updateSourceStatus)
  const fetchAlerts = useAlertStore((s) => s.fetchAlerts)
  const fetchSources = useSourceStore((s) => s.fetchSources)

  useWebSocket((msg: WsMessage) => {
    switch (msg.type) {
      case 'alert': {
        const alertData = msg.data as WsAlertData
        prependAlert({
          id: alertData.id,
          opinion_id: 0,
          level: alertData.level as 'red' | 'orange' | 'yellow' | 'none',
          rule: '',
          title: alertData.title,
          message: alertData.message,
          status: 'active',
          created_at: alertData.created_at,
          resolved_at: null,
        })
        fetchAlerts()
        break
      }
      case 'opinion_update':
        applyWsUpdate(msg)
        break
      case 'source_status': {
        const srcData = msg.data as WsSourceStatusData
        updateSourceStatus(srcData.name, srcData.status)
        fetchSources()
        break
      }
    }
  })

  return null
}

export default function App() {
  return (
    <BrowserRouter>
      <WebSocketHandler />
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="opinions" element={<OpinionMonitor />} />
          <Route path="alerts" element={<AlertCenter />} />
          <Route path="reports" element={<ReportView />} />
          <Route path="sources" element={<DataSources />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
