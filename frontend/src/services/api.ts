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

// Supported language info (from GET /coding/languages)
export interface SupportedLanguageInfo {
  id: string;
}

// Coding problem summary (dashboard list item)
export interface CodingProblemSummary {
  id: string;
  title: string;
  difficulty: string;
  category_id: string | null;
  category_name: string | null;
  languages: string[];
  points: number;
  estimated_time_seconds: number;
  completed_count: number;
}

// Full coding question detail (problem page)
// Matches backend CodingQuestionDetailResponse shape
export interface CodingQuestionDetail {
  id: string;
  title: string;
  stem: string;
  explanation: string | null;
  question_type: string;
  difficulty: string;
  category_id: string | null;
  category_name: string | null;
  estimated_time_seconds: number;
  points: number;
  sample_test_cases: Array<{
    id: string;
    input_data: string;
    test_case_type: string;
    description: string | null;
    sort_order: number;
  }>;
  languages: string[];
  category?: {
    id: string;
    name: string;
    path: string | null;
  } | null;
  constraints?: string;
  assets?: Array<{
    id: string;
    name?: string;
    input_format?: string;
    output_format?: string;
  }>;
}

// Execution result (from GET /coding/submissions/{id}/result)
export interface ExecutionResult {
  submission_id: string;
  status: string;
  test_results: Array<{
    test_case_index: number;
    passed: boolean;
    input_data: string;
    expected_output: string;
    actual_output: string;
    execution_time_ms: number | null;
    memory_used_mb: number | null;
    status: string;
    error_message: string | null;
    error_trace: string | null;
  }>;
  passed_count: number;
  total_count: number;
  score: number | null;
  execution_time_ms: number | null;
  max_memory_mb: number | null;
  error_message: string | null;
  error_trace: string | null;
  started_at: string | null;
  completed_at: string | null;
}

// Submission record (from GET /coding/submissions)
export interface SubmissionRecord {
  id: string;
  question_id: string;
  language: string;
  status: string;
  score: number | null;
  points_earned: number | null;
  execution_time_ms: number | null;
  created_at: string;
  test_results?: Array<{
    test_case_index: number;
    passed: boolean;
    input_data: string;
    expected_output: string;
    actual_output: string;
    execution_time_ms: number | null;
    memory_used_mb: number | null;
    status: string;
    error_message: string | null;
    error_trace: string | null;
  }> | null;
  started_at: string | null;
  completed_at: string | null;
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

export interface StudentDashboardData {
  student: {
    id: string;
    full_name: string;
    email: string;
    student_id: string | null;
    institution_name: string | null;
  } | null;
  progress: {
    questions_attempted: number;
    questions_answered: number;
    questions_correct: number;
    accuracy: number | null;
    completed_assessments: number;
    avg_assessment_score: number | null;
  } | null;
  categories: Array<{
    category_id: string | null;
    category_name: string | null;
    category_path: string | null;
    questions_attempted: number;
    questions_answered: number;
    questions_correct: number;
    accuracy: number | null;
  }>;
  xp: {
    total_xp: number;
    level: number;
    xp_to_next_level: number;
    level_up_threshold: number;
  } | null;
  streak: {
    current_streak: number;
    longest_streak: number;
    last_active_date: string | null;
  } | null;
  recent_assessments: Array<{
    id: string;
    assessment_id: string;
    assessment_title: string;
    assessment_type: string;
    status: string;
    score: number | null;
    percentage: number | null;
    passed: boolean | null;
    started_at: string | null;
    submitted_at: string | null;
    time_spent_seconds: number;
  }>;
  recent_activity: Array<{
    id: string;
    reward_type: string;
    title: string;
    description: string | null;
    amount: number | null;
    source_type: string | null;
    source_id: string | null;
    created_at: string;
  }>;
  badges: Array<{
    id: string;
    slug: string;
    title: string;
    description: string | null;
    icon: string | null;
    unlocked_at: string | null;
  }>;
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

  async request<T>(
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

    if (response.status === 204) {
      return undefined as T;
    }

    return response.json();
  }

  // Health check
  async healthCheck(): Promise<HealthResponse> {
    return this.request<HealthResponse>('/health', { method: 'GET' });
  }

  async getRoot(): Promise<RootResponse> {
    return this.request<RootResponse>('/', { method: 'GET' });
  }

  // Authentication
  async login(request: LoginRequest): Promise<LoginResponse> {
    const response = await this.request<LoginResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(request),
    });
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
    await this.request('/auth/logout', { method: 'POST' });
    this.setToken(null);
  }

  async getCurrentUser(): Promise<User> {
    return this.request<User>('/auth/me', { method: 'GET' });
  }

  async getStudentDashboard(): Promise<StudentDashboardData> {
    const student = await this.request<{ id: string; full_name: string; email: string; student_id: string | null; institution_name: string | null }>('/profiles/student/me', { method: 'GET' });
    const [progress, categories, xp, streak, attempts, activity, badges] = await Promise.all([
      this.request<{ questions_attempted: number; questions_answered: number; questions_correct: number; accuracy: number | null; completed_assessments: number; avg_assessment_score: number | null }>('/gamification/progress/summary', { method: 'GET' }),
      this.request<{ items: Array<{ category_id: string | null; category_name: string | null; category_path: string | null; questions_attempted: number; questions_answered: number; questions_correct: number; accuracy: number | null }> }>('/gamification/progress/categories', { method: 'GET' }),
      this.request<{ total_xp: number; level: number; xp_to_next_level: number; level_up_threshold: number }>('/gamification/xp', { method: 'GET' }),
      this.request<{ current_streak: number; longest_streak: number; last_active_date: string | null }>('/gamification/streak', { method: 'GET' }),
      this.request<{ items: Array<{ id: string; assessment_id: string; assessment_title: string; assessment_type: string; status: string; score: number | null; percentage: number | null; passed: boolean | null; started_at: string | null; submitted_at: string | null; time_spent_seconds: number }> }>('/my/attempts?page=1&page_size=5', { method: 'GET' }),
      this.request<{ items: Array<{ id: string; reward_type: string; title: string; description: string | null; amount: number | null; source_type: string | null; source_id: string | null; created_at: string }> }>('/gamification/rewards/history?page=1&page_size=10', { method: 'GET' }),
      this.request<{ items: Array<{ id: string; slug: string; title: string; description: string | null; icon: string | null; unlocked_at: string }> }>('/gamification/achievements/earned', { method: 'GET' }),
    ]);
    return {
      student,
      progress,
      categories: categories.items,
      xp,
      streak: { current_streak: streak.current_streak, longest_streak: streak.longest_streak, last_active_date: streak.last_active_date },
      recent_assessments: attempts.items,
      recent_activity: activity.items,
      badges: badges.items.map(b => ({ id: b.id, slug: b.slug, title: b.title, description: b.description, icon: b.icon, unlocked_at: b.unlocked_at })),
    };
  }

  // Coding practice endpoints

  /** Fetch coding problem list for dashboard (filtered by difficulty/topic) */
  async fetchCodingQuestions(opts: {
    difficulty?: string | null;
    topic?: string | null;
    limit?: number;
    offset?: number;
  } = {}): Promise<CodingProblemSummary[]> {
    const params = new URLSearchParams();
    if (opts.difficulty) params.set('difficulty', opts.difficulty);
    if (opts.topic) params.set('topic', opts.topic);
    if (opts.limit) params.set('limit', String(opts.limit));
    if (opts.offset) params.set('offset', String(opts.offset));
    return this.request<CodingProblemSummary[]>(`/coding/problems?${params.toString()}`, { method: 'GET' });
  }

  /** Fetch full coding question detail by ID */
  async fetchCodingQuestion(questionId: string): Promise<CodingQuestionDetail> {
    return this.request<CodingQuestionDetail>(`/coding/questions/${encodeURIComponent(questionId)}`, { method: 'GET' });
  }

  /** Create a code submission (returns { id }) */
  async createCodeSubmission(questionId: string, language: string, sourceCode: string): Promise<{ id: string }> {
    return this.request<{ id: string }>('/coding/submissions', {
      method: 'POST',
      body: JSON.stringify({ question_id: questionId, language, source_code: sourceCode }),
    });
  }

  /** Trigger execution of a pending submission */
  async executeCodeSubmission(submissionId: string): Promise<void> {
    await this.request(`/coding/submissions/${encodeURIComponent(submissionId)}/execute`, { method: 'POST' });
  }

  /** Poll execution result for a submission */
  async getExecutionResult(submissionId: string): Promise<ExecutionResult> {
    return this.request<ExecutionResult>(`/coding/submissions/${encodeURIComponent(submissionId)}/result`, { method: 'GET' });
  }

  /** Fetch submission history for a question */
  async getSubmissionHistory(questionId: string): Promise<SubmissionRecord[]> {
    return this.request<SubmissionRecord[]>(`/coding/submissions?question_id=${encodeURIComponent(questionId)}`, { method: 'GET' });
  }

  // Analytics / reports

  async getStudentAnalytics(): Promise<{ student_id: string; summary: Record<string, unknown>; category_strengths: Array<Record<string, unknown>>; trend: Array<Record<string, unknown>>; total_trend_points: number; page: number; page_size: number }> {
    return this.request<{ student_id: string; summary: Record<string, unknown>; category_strengths: Array<Record<string, unknown>>; trend: Array<Record<string, unknown>>; total_trend_points: number; page: number; page_size: number }>('/analytics/me', { method: 'GET' });
  }

  // AI quiz endpoints

  /** Generate AI quiz questions */
  async generateQuizQuestions(params: {
    topic?: string | null;
    difficulty?: string | null;
    question_count?: number;
    category_strengths?: Array<{ category_id: string; category_name: string; accuracy_percent: number | null; questions_answered: number }> | null;
    student_name?: string | null;
  }): Promise<{ available: boolean; content: string | null; error: string | null; provider: string; metadata: Record<string, unknown> }> {
    return this.request<{ available: boolean; content: string | null; error: string | null; provider: string; metadata: Record<string, unknown> }>('/ai/generate-quiz', {
      method: 'POST',
      body: JSON.stringify(params),
    });
  }

  // Supabase
  async linkSupabaseAccount(token: string, userId: string): Promise<void> {
    await this.request('/supabase/link-account', {
      method: 'POST',
      body: JSON.stringify({ token, user_id: userId }),
    });
  }

  // Auth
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

// Convenient named exports that delegate to the api singleton
export const fetchCodingQuestions = api.fetchCodingQuestions.bind(api);
export const fetchCodingQuestion = api.fetchCodingQuestion.bind(api);
export const createCodeSubmission = api.createCodeSubmission.bind(api);
export const executeCodeSubmission = api.executeCodeSubmission.bind(api);
export const getExecutionResult = api.getExecutionResult.bind(api);
export const getSubmissionHistory = api.getSubmissionHistory.bind(api);
export const generateQuizQuestions = api.generateQuizQuestions.bind(api);
