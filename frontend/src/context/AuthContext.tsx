/* oxlint-disable react/only-export-components */
import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import {
  getStoredToken,
  getStoredUserEmail,
  removeStoredToken,
} from '../api/client';
import * as authApi from '../api/auth';
import type { AuthToken, User } from '../api/types';

export interface AuthContextType {
  token: string | null;
  userEmail: string | null;
  isAuthenticated: boolean;
  isAuthModalOpen: boolean;
  openAuthModal: () => void;
  closeAuthModal: () => void;
  login: (payload: authApi.LoginPayload) => Promise<AuthToken>;
  register: (payload: authApi.RegisterPayload) => Promise<User>;
  logout: () => void;
}

export const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(getStoredToken());
  const [userEmail, setUserEmail] = useState<string | null>(getStoredUserEmail());
  const [isAuthModalOpen, setIsAuthModalOpen] = useState<boolean>(false);

  const logout = useCallback(() => {
    removeStoredToken();
    setToken(null);
    setUserEmail(null);
  }, []);

  useEffect(() => {
    const handleAuthExpired = () => {
      logout();
      setIsAuthModalOpen(true);
    };

    window.addEventListener('auth:expired', handleAuthExpired);
    return () => window.removeEventListener('auth:expired', handleAuthExpired);
  }, [logout]);

  const login = async (payload: authApi.LoginPayload): Promise<AuthToken> => {
    const res = await authApi.login(payload);
    setToken(res.access_token);
    setUserEmail(payload.username);
    setIsAuthModalOpen(false);
    return res;
  };

  const register = async (payload: authApi.RegisterPayload): Promise<User> => {
    const res = await authApi.register(payload);
    return res;
  };

  const openAuthModal = () => setIsAuthModalOpen(true);
  const closeAuthModal = () => setIsAuthModalOpen(false);

  return (
    <AuthContext.Provider
      value={{
        token,
        userEmail,
        isAuthenticated: !!token,
        isAuthModalOpen,
        openAuthModal,
        closeAuthModal,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextType {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
