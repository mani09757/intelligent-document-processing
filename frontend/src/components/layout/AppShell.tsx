import React, { useState, useEffect } from 'react';
import { useAuth } from '../../context/AuthContext';
import { StatusBar } from './StatusBar';
import { AuthModal } from '../auth/AuthModal';
import { getHealth, getDbHealth } from '../../api/health';
import type { SystemHealth, DatabaseHealth } from '../../api/types';
import {
  LayoutDashboard,
  FileText,
  Upload,
  GitBranch,
  MessageSquare,
  Database,
  BarChart3,
  Terminal,
  Settings,
  PanelLeft,
  LogIn,
  LogOut,
  User,
} from 'lucide-react';

export type ActiveNavTab =
  | 'overview'
  | 'documents'
  | 'upload'
  | 'pipeline'
  | 'assistant'
  | 'vector_store'
  | 'analytics'
  | 'logs'
  | 'settings';

interface AppShellProps {
  activeTab: ActiveNavTab;
  onSelectTab: (tab: ActiveNavTab) => void;
  lastQueryLatencyMs: number | null;
  activeModel: string | null;
  children: React.ReactNode;
}

export const AppShell: React.FC<AppShellProps> = ({
  activeTab,
  onSelectTab,
  lastQueryLatencyMs,
  activeModel,
  children,
}) => {
  const { isAuthenticated, userEmail, logout, openAuthModal, isAuthModalOpen, closeAuthModal } = useAuth();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [sysHealth, setSysHealth] = useState<SystemHealth | null>(null);
  const [dbHealth, setDbHealth] = useState<DatabaseHealth | null>(null);
  const [backendHealthy, setBackendHealthy] = useState<boolean | null>(null);

  useEffect(() => {
    let mounted = true;
    const probe = async () => {
      const [sys, db] = await Promise.allSettled([getHealth(), getDbHealth()]);
      if (!mounted) return;
      if (sys.status === 'fulfilled') {
        setSysHealth(sys.value);
        setBackendHealthy(sys.value.status === 'healthy');
      } else {
        setBackendHealthy(false);
      }
      setDbHealth(db.status === 'fulfilled' ? db.value : null);
    };
    void probe();
    const timer = setInterval(() => void probe(), 15000);
    return () => {
      mounted = false;
      clearInterval(timer);
    };
  }, []);

  const dbHealthy = dbHealth?.status === 'healthy';
  const navItems: Array<{ id: ActiveNavTab; label: string; icon: React.FC<{ size?: number; color?: string }> }> = [
    { id: 'overview', label: 'Overview', icon: LayoutDashboard },
    { id: 'documents', label: 'Documents', icon: FileText },
    { id: 'upload', label: 'Upload', icon: Upload },
    { id: 'pipeline', label: 'Processing Pipeline', icon: GitBranch },
    { id: 'assistant', label: 'AI Assistant', icon: MessageSquare },
    { id: 'vector_store', label: 'Vector Store', icon: Database },
    { id: 'analytics', label: 'Analytics', icon: BarChart3 },
    { id: 'logs', label: 'System Logs', icon: Terminal },
    { id: 'settings', label: 'Settings', icon: Settings },
  ];

  const healthLabel =
    backendHealthy === null
      ? 'Connecting...'
      : backendHealthy && dbHealthy
      ? 'System Online'
      : backendHealthy
      ? 'API Online'
      : 'Offline';

  const healthDotClass =
    backendHealthy === null ? 'warning' : backendHealthy && dbHealthy ? 'healthy' : backendHealthy ? 'warning' : 'error';

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100vh',
        width: '100vw',
        overflow: 'hidden',
        backgroundColor: 'var(--bg-canvas)',
        color: 'var(--text-primary)',
      }}
    >
      <header
        style={{
          height: 'var(--header-height)',
          minHeight: 'var(--header-height)',
          backgroundColor: 'var(--bg-surface)',
          borderBottom: '1px solid var(--border-subtle)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '0 16px',
          userSelect: 'none',
          zIndex: 45,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <div
            style={{
              width: '28px',
              height: '28px',
              borderRadius: '8px',
              backgroundColor: 'var(--color-ink)',
              color: '#FFFFFF',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}
          >
            <FileText size={15} />
          </div>
          <div>
            <div style={{ fontWeight: 600, fontSize: '14px', letterSpacing: '-0.02em', color: 'var(--text-primary)', lineHeight: 1.2 }}>
              IntelliDoc AI
            </div>
            <div style={{ fontSize: '11.5px', color: 'var(--text-secondary)', lineHeight: 1.2 }}>
              Document Intelligence Workspace
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '4px 10px',
              borderRadius: '999px',
              backgroundColor: 'var(--bg-subtle)',
              border: '1px solid var(--border-subtle)',
              fontSize: '12px',
              fontWeight: 500,
              color: backendHealthy === false ? 'var(--color-rose)' : 'var(--text-secondary)',
            }}
            title="Live API & database status"
          >
            <span className={`status-dot ${healthDotClass}`} />
            <span>{healthLabel}</span>
          </div>

          {isAuthenticated ? (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                  padding: '5px 11px',
                  borderRadius: '999px',
                  backgroundColor: 'var(--bg-subtle)',
                  border: '1px solid var(--border-subtle)',
                  fontSize: '12px',
                  color: 'var(--text-primary)',
                }}
              >
                <User size={13} color="var(--text-secondary)" />
                <span>{userEmail || 'Account'}</span>
              </div>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={logout}
                style={{ padding: '5px 12px', fontSize: '12px' }}
                title="Logout"
              >
                <LogOut size={13} />
                <span>Logout</span>
              </button>
            </div>
          ) : (
            <button
              type="button"
              className="btn btn-primary"
              onClick={openAuthModal}
              style={{ padding: '6px 14px', fontSize: '12.5px' }}
            >
              <LogIn size={13} />
              <span>Sign In</span>
            </button>
          )}
        </div>
      </header>

      <div style={{ display: 'flex', flex: 1, overflow: 'hidden' }}>
        <nav
          aria-label="Primary Navigation"
          style={{
            width: sidebarCollapsed ? 'var(--sidebar-collapsed-width)' : 'var(--sidebar-expanded-width)',
            minWidth: sidebarCollapsed ? 'var(--sidebar-collapsed-width)' : 'var(--sidebar-expanded-width)',
            backgroundColor: 'var(--bg-subtle)',
            borderRight: '1px solid var(--border-subtle)',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            transition: 'width 0.18s ease, min-width 0.18s ease',
            userSelect: 'none',
            zIndex: 40,
          }}
        >
          <div style={{ padding: '12px 8px', display: 'flex', flexDirection: 'column', gap: '2px', overflowY: 'auto' }}>
            {navItems.map((item) => {
              const isActive = activeTab === item.id;
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onSelectTab(item.id)}
                  title={sidebarCollapsed ? item.label : undefined}
                  aria-current={isActive ? 'page' : undefined}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '10px',
                    padding: sidebarCollapsed ? '9px 12px' : '8px 12px',
                    borderRadius: '10px',
                    border: 'none',
                    backgroundColor: isActive ? 'var(--bg-surface)' : 'transparent',
                    boxShadow: isActive ? '0 1px 2px rgba(10, 10, 10, 0.05)' : 'none',
                    color: isActive ? 'var(--text-primary)' : 'var(--text-secondary)',
                    cursor: 'pointer',
                    textAlign: 'left',
                    fontSize: '13px',
                    fontWeight: isActive ? 600 : 500,
                    width: '100%',
                  }}
                >
                  <Icon size={16} color={isActive ? 'var(--text-primary)' : 'var(--text-secondary)'} />
                  {!sidebarCollapsed && (
                    <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {item.label}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          <div style={{ padding: '10px 8px', borderTop: '1px solid var(--border-subtle)' }}>
            <button
              type="button"
              className="btn btn-ghost"
              onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
              style={{ width: '100%', justifyContent: sidebarCollapsed ? 'center' : 'flex-start', padding: '7px 10px', fontSize: '12px' }}
              title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            >
              <PanelLeft size={14} />
              {!sidebarCollapsed && <span>Collapse</span>}
            </button>
          </div>
        </nav>

        <main style={{ flex: 1, overflow: 'hidden', position: 'relative', backgroundColor: 'var(--bg-canvas)' }}>
          {children}
        </main>
      </div>

      <StatusBar
        sysHealth={sysHealth}
        dbHealth={dbHealth}
        isOnline={backendHealthy ?? false}
        lastQueryLatencyMs={lastQueryLatencyMs}
        activeModel={activeModel}
      />
      <AuthModal isOpen={isAuthModalOpen} onClose={closeAuthModal} />
    </div>
  );
};
