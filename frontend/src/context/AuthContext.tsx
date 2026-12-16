import { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { api, User, LoginRequest, StudentRegistrationRequest, TeacherRegistrationRequest, RegistrationResponse } from '../services/api';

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
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Initialize auth state from localStorage
  useEffect(() => {
    const initAuth = async () => {
      const storedToken = localStorage.getItem('access_token');
      if (storedToken) {
        api.setToken(storedToken);
        setToken(storedToken);
        try {
          const userData = await api.getCurrentUser();
          setUser(userData);
        } catch {
          // Token is invalid or expired
          api.setToken(null);
          localStorage.removeItem('access_token');
        }
      }
      setIsLoading(false);
    };

    initAuth();
  }, []);

  const login = async (credentials: LoginRequest): Promise<User> => {
    const response = await api.login(credentials);
    setUser(response.user);
    setToken(response.token.access_token);
    return response.user;
  };

  const registerStudent = async (data: StudentRegistrationRequest): Promise<RegistrationResponse> => {
    return api.registerStudent(data);
  };

  const registerTeacher = async (data: TeacherRegistrationRequest): Promise<RegistrationResponse> => {
    return api.registerTeacher(data);
  };

  const logout = async () => {
    await api.logout();
    // Clear any cached user-specific data
    localStorage.removeItem('access_token');
    sessionStorage.clear();
    setUser(null);
    setToken(null);
  };

  const checkAuth = async () => {
    if (token) {
      try {
        const userData = await api.getCurrentUser();
        setUser(userData);
      } catch {
        await logout();
      }
    }
  };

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