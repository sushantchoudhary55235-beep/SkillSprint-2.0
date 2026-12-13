const API_BASE_URL = import.meta.env.VITE_API_URL || '/api/v1';

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
}

export interface RootResponse {
  name: string;
  version: string;
  description: string;
  status: string;
}

// Authentication types
export interface User {
  id: string;
  email: string;
  full_name: string;
  role: 'student' | 'teacher' | 'admin';
  status: string;
  is_verified: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface Token {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export interface LoginRequest {
  email: string;
  password: string;
  role: 'student' | 'teacher' | 'admin';
  remember_me?: boolean;
}

export interface LoginResponse {
  user: User;
  token: Token;
}

export interface StudentRegistrationRequest {
  first_name: string;
  last_name: string;
  email: string;
  student_id: string;
  institution_id?: string;
  institution_name?: string;
  password: string;
  confirm_password: string;
}

export interface TeacherRegistrationRequest {
  first_name: string;
  last_name: string;
  email: string;
  employee_id: string;
  institution_id?: string;
  institution_name?: string;
  department?: string;
  designation?: string;
  password: string;
  confirm_password: string;
}

export interface RegistrationResponse {
  message: string;
  user_id: string;
  email: string;
  role: string;
  status: string;
  requires_approval: boolean;
}

export interface ApiError {
  detail: string;
}

class ApiService {
  private baseUrl: string;
  private token: string | null = null;

  constructor(baseUrl: string = API_BASE_URL) {
    this.baseUrl = baseUrl;
    // Load token from localStorage on initialization
    this.token = localStorage.getItem('access_token');
  }

  setToken(token: string | null) {
    this.token = token;
    if (token) {
      localStorage.setItem('access_token', token);
    } else {
      localStorage.removeItem('access_token');
    }
  }

  getToken(): string | null {
    return this.token;
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
      ...options.headers,
    };

    if (this.token) {
      (headers as Record<string, string>)['Authorization'] = `Bearer ${this.token}`;
    }

    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      ...options,
      headers,
    });

    if (!response.ok) {
      let errorMessage = `Request failed: ${response.status}`;
      try {
        const errorData: ApiError = await response.json();
        errorMessage = errorData.detail || errorMessage;
      } catch {
        // Use default error message
      }
      throw new Error(errorMessage);
    }

    // Handle 204 No Content
    if (response.status === 204) {
      return undefined as T;
    }

    return response.json();
  }

  // Health check
  async healthCheck(): Promise<HealthResponse> {
    return this.request<HealthResponse>('/health', {
      method: 'GET',
    });
  }

  async getRoot(): Promise<RootResponse> {
    return this.request<RootResponse>('/', {
      method: 'GET',
    });
  }

  // Authentication
  async login(request: LoginRequest): Promise<LoginResponse> {
    const response = await this.request<LoginResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(request),
    });

    // Store the token
    if (response.token?.access_token) {
      this.setToken(response.token.access_token);
    }

    return response;
  }

  async registerStudent(request: StudentRegistrationRequest): Promise<RegistrationResponse> {
    return this.request<RegistrationResponse>('/auth/register/student', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async registerTeacher(request: TeacherRegistrationRequest): Promise<RegistrationResponse> {
    return this.request<RegistrationResponse>('/auth/register/teacher', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async logout(): Promise<void> {
    await this.request('/auth/logout', {
      method: 'POST',
    });
    this.setToken(null);
  }

  async getCurrentUser(): Promise<User> {
    return this.request<User>('/auth/me', {
      method: 'GET',
    });
  }

  async refreshToken(): Promise<Token> {
    const token = this.getToken();
    if (!token) {
      throw new Error('No token available');
    }
    return this.request<Token>('/auth/refresh', {
      method: 'POST',
      body: JSON.stringify({ refresh_token: token }),
    });
  }
}

export const api = new ApiService();