import { createContext, useContext, useState, useEffect, ReactNode, useCallback } from 'react';
import { api, User, LoginRequest, StudentRegistrationRequest, TeacherRegistrationRequest, RegistrationResponse } from '../services/api';
import { supabaseAuth, SupabaseSession, SupabaseUser } from '../services/supabase';

// Type assertion helper for onAuthStateChange return type
type AuthSubscription = { unsubscribe: () => void };

interface AuthContextType {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (credentials: LoginRequest) => Promise<User>;
  registerStudent: (data: StudentRegistrationRequest) => Promise<RegistrationResponse>;
  registerTeacher: (data: TeacherRegistrationRequest) => Promise<RegistrationResponse>;
  logout: () => Promise<void>;
  checkAuth: () => Promise<void>;
  supabaseSession: SupabaseSession | null;
  supabaseUser: SupabaseUser | null;
  linkSupabaseAccount: (token: string, userId: string) => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [supabaseSession, setSupabaseSession] = useState<SupabaseSession | null>(null);
  const [supabaseUser, setSupabaseUser] = useState<SupabaseUser | null>(null);

  // Initialize auth state
  useEffect(() => {
    const initAuth = async () => {
      setIsLoading(true);
      
      // Try Supabase first
      const isSbAuth = await supabaseAuth.isAuthenticated();
      if (isSbAuth) {
        const session = await supabaseAuth.getSession();
        const sbUser = await supabaseAuth.getCurrentUser();
        setSupabaseSession(session);
        setSupabaseUser(sbUser);
        
        // Map Supabase user to our User type if session exists
        if (session?.access_token && sbUser) {
          // We don't have the full User from Supabase, so we use the API to get it
          try {
            const userData = await api.getCurrentUser();
            setUser(userData);
            setToken(session.access_token);
          } catch {
            // Token might be invalid, clear it
            api.setToken(null);
          }
        }
      } else {
        // Fall back to legacy auth
        const storedToken = localStorage.getItem('access_token');
        if (storedToken) {
          api.setToken(storedToken);
          setToken(storedToken);
          try {
            const userData = await api.getCurrentUser();
            setUser(userData);
          } catch {
            api.setToken(null);
            localStorage.removeItem('access_token');
          }
        }
      }
      setIsLoading(false);
    };

    initAuth();

    // Listen for Supabase auth state changes
    const subscription = supabaseAuth.onAuthStateChange(
      (event, session) => {
        setSupabaseSession(session);
        if (session?.user) {
          setSupabaseUser(session.user);
          setToken(session.access_token);
          api.setToken(session.access_token);
          
          // Fetch full user data from API
          api.getCurrentUser().then(userData => {
            setUser(userData);
          }).catch(() => {
            // Clear user if we can't fetch from API
            setUser(null);
          });
        } else {
          setSupabaseUser(null);
          if (event === 'SIGNED_OUT') {
            setUser(null);
            setToken(null);
            api.setToken(null);
          }
        }
      }
    ) as AuthSubscription;

    return () => subscription.unsubscribe();
  }, []);

  const login = useCallback(async (credentials: LoginRequest): Promise<User> => {
    // Check if Supabase is configured
    const isSbAuth = await supabaseAuth.isAuthenticated();
    if (isSbAuth) {
      const session = await supabaseAuth.login(credentials.email, credentials.password);
      setSupabaseSession(session);
      setToken(session.access_token);
      api.setToken(session.access_token);
      
      // Fetch full user data from API
      const userData = await api.getCurrentUser();
      setUser(userData);
      return userData;
    }
    
    // Fall back to legacy auth
    const response = await api.login(credentials);
    setUser(response.user);
    setToken(response.token.access_token);
    return response.user;
  }, []);

  const registerStudent = useCallback(async (data: StudentRegistrationRequest): Promise<RegistrationResponse> => {
    return api.registerStudent(data);
  }, []);

  const registerTeacher = useCallback(async (data: TeacherRegistrationRequest): Promise<RegistrationResponse> => {
    return api.registerTeacher(data);
  }, []);

  const logout = useCallback(async () => {
    // Logout from Supabase first
    await supabaseAuth.logout();
    
    // Then logout from API
    await api.logout();
    
    localStorage.removeItem('access_token');
    sessionStorage.clear();
    setUser(null);
    setToken(null);
    setSupabaseSession(null);
    setSupabaseUser(null);
  }, []);

  const checkAuth = useCallback(async () => {
    if (token) {
      try {
        const userData = await api.getCurrentUser();
        setUser(userData);
      } catch {
        await logout();
      }
    }
  }, [token, logout]);

  const linkSupabaseAccount = useCallback(async (token: string, userId: string) => {
    await api.linkSupabaseAccount(token, userId);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoading,
        isAuthenticated: !!user && !!token,
        login,
        registerStudent,
        registerTeacher,
        logout,
        checkAuth,
        supabaseSession,
        supabaseUser,
        linkSupabaseAccount,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
