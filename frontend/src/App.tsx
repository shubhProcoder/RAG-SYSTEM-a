import { AppLayout } from './components/layout/AppLayout'
import { DocumentPanel } from './components/documents/DocumentPanel'
import { ChatPanel } from './components/chat/ChatPanel'

function App() {
  return (
    <AppLayout>
      <DocumentPanel />
      <ChatPanel />
    </AppLayout>
  )
}

export default App
