import React, { useState } from 'react';
import { AuthProvider, useAuth } from './context/AuthContext';
import { AppShell, type ActiveNavTab } from './components/layout/AppShell';
import { WorkspaceView } from './views/WorkspaceView';
import { OverviewView } from './views/OverviewView';
import { UploadPage } from './views/UploadPage';
import { ProcessingPipelinePage } from './views/ProcessingPipelinePage';
import { AIAssistantPage } from './views/AIAssistantPage';
import { VectorStorePage } from './views/VectorStorePage';
import { AnalyticsPage, type QueryTelemetryEntry } from './views/AnalyticsPage';
import { SystemLogsPage } from './views/SystemLogsPage';
import { SettingsPage } from './views/SettingsPage';

export const AppContent: React.FC = () => {
  const { isAuthenticated, userEmail } = useAuth();
  const [activeTab, setActiveTab] = useState<ActiveNavTab>('documents');
  const [lastQueryLatencyMs, setLastQueryLatencyMs] = useState<number | null>(null);
  const [activeModel, setActiveModel] = useState<string | null>(null);
  const [telemetry, setTelemetry] = useState<QueryTelemetryEntry[]>([]);

  const handleQueryComplete = (
    latencyMs: number,
    modelUsed: string,
    question?: string,
    totalMs?: number,
    timing?: Record<string, number | undefined>
  ) => {
    setLastQueryLatencyMs(latencyMs);
    setActiveModel(modelUsed);
    if (question) {
      setTelemetry((prev) => [
        {
          timestamp: new Date().toLocaleTimeString(),
          question,
          modelUsed,
          totalMs: totalMs ?? latencyMs,
          embedMs: ((timing?.embedding_time_seconds ?? timing?.embedding ?? 0) as number) * 1000,
          retrievalMs: ((timing?.retrieval_time_seconds ?? timing?.retrieval ?? 0) as number) * 1000,
          contextMs: ((timing?.context_construction_time_seconds ?? timing?.context ?? 0) as number) * 1000,
          inferenceMs: ((timing?.inference_time_seconds ?? timing?.inference ?? 0) as number) * 1000,
        },
        ...prev,
      ]);
    }
  };

  return (
    <AppShell
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      lastQueryLatencyMs={lastQueryLatencyMs}
      activeModel={activeModel}
    >
      {activeTab === 'overview' && (
        <OverviewView
          onGoToDocuments={() => setActiveTab('documents')}
          onGoToUpload={() => setActiveTab('upload')}
        />
      )}
      {/* Keyed by account: signing in/out or switching user starts from a clean workspace. */}
      {activeTab === 'documents' && (
        <WorkspaceView key={isAuthenticated ? userEmail ?? 'user' : 'signed-out'} onQueryComplete={handleQueryComplete} />
      )}
      {activeTab === 'upload' && <UploadPage onOpenDocuments={() => setActiveTab('documents')} />}
      {activeTab === 'pipeline' && <ProcessingPipelinePage />}
      {activeTab === 'assistant' && <AIAssistantPage onQueryComplete={handleQueryComplete} />}
      {activeTab === 'vector_store' && <VectorStorePage />}
      {activeTab === 'analytics' && <AnalyticsPage telemetry={telemetry} />}
      {activeTab === 'logs' && <SystemLogsPage />}
      {activeTab === 'settings' && <SettingsPage />}
    </AppShell>
  );
};

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
};

export default App;
