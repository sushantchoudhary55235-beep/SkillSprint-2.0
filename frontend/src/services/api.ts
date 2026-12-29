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

export interface LearningRoadmapItem {
  category_id: string;
  category_name: string;
  category_path: string;
  questions_attempted: number;
  questions_answered: number;
  questions_correct: number;
  accuracy: number | null;
  priority: 'high' | 'medium' | 'maintain';
  recommendation: string;
  suggested_questions: number;
  estimated_minutes: number;
}

export interface LearningRoadmapData {
  items: LearningRoadmapItem[];
  total: number;
  based_on_attempts: number;
}

export interface LeaderboardEntry {
  rank: number;
  student_id: string;
  display_name: string;
  total_xp: number;
  level: number;
  is_current_student: boolean;
}

export interface LeaderboardData {
  scope: 'global' | 'institution';
  period?: 'all' | 'weekly' | 'monthly';
  items: LeaderboardEntry[];
  total_students: number;
  current_student_rank: number | null;
  page: number;
  page_size: number;
}

export interface LearningQuestion {
  id: string;
  title: string;
  stem: string;
  question_type: string;
  difficulty: string;
  category_id: string | null;
  category_name: string | null;
  points: number;
  options: Array<{ id: string; text: string; sort_order: number }>;
  selected_option_ids: string[];
  answered: boolean;
  is_correct: boolean | null;
}

export interface SkillTopic {
  category_id: string;
  category_name: string;
  accuracy: number | null;
}

export interface LearningStatusData {
  activated: boolean;
  status: string;
  skill_profile: {
    overall_accuracy?: number | null;
    questions_answered?: number;
    questions_correct?: number;
    weak_topics?: SkillTopic[];
    strong_topics?: SkillTopic[];
    categories?: Record<string, { category_name: string; accuracy: number | null; questions_answered: number }>;
  };
  current_difficulty: string;
  daily_goal_questions: number;
  diagnostic_attempt_id: string | null;
  activated_at: string | null;
  paused_at: string | null;
  last_session_date: string | null;
}

export interface LearningSessionData {
  id: string;
  session_date: string;
  mode: 'daily' | 'practice' | 'challenge' | 'revision';
  difficulty: string;
  topic_id: string;
  topic_name: string;
  total_questions: number;
  answered_questions: number;
  correct_count: number;
  completed: boolean;
  xp_awarded: number;
  time_limit_seconds: number | null;
  created_at: string;
  completed_at: string | null;
  questions: LearningQuestion[];
}

export interface LearningAnswerResult {
  question_id: string;
  is_correct: boolean;
  score: number;
  answered_questions: number;
  total_questions: number;
}

export interface LearningCompleteResult {
  session_id: string;
  score: number;
  correct_count: number;
  total_questions: number;
  xp_awarded: number;
  newly_unlocked_achievements: string[];
  difficulty_updated: string | null;
}

export interface CompetitionSummaryData {
  id: string;
  title: string;
  description: string | null;
  kind: 'daily_challenge' | 'weekly_mission' | 'weekly_competition' | 'monthly_competition' | 'tournament';
  scope: string;
  status: string;
  start_at: string;
  end_at: string;
  difficulty: string | null;
  question_count: number;
  xp_reward: number;
  bonus_xp: number;
  joined: boolean;
  participant_status: string | null;
  score: number | null;
  rank: number | null;
}

export interface CompetitionDetailData extends CompetitionSummaryData {
  questions: LearningQuestion[];
  answered_count: number;
  correct_count: number;
}

export interface CompetitionCompleteResult {
  participant_id: string;
  competition_id: string;
  score: number;
  correct_count: number;
  answered_count: number;
  total_questions: number;
  rank: number;
  xp_awarded: number;
  bonus_xp: number;
  newly_unlocked_achievements: string[];
}

export interface RankingHistoryData {
  id: string;
  competition_id: string | null;
  competition_title: string | null;
  scope: string;
  period_type: string;
  period_key: string;
  rank: number;
  score: number;
  xp_awarded: number;
  recorded_at: string;
}

export interface TeacherProfileData {
  user: User;
  teacher_profile: {
    id: string;
    user_id: string;
    employee_id: string;
    institution_id: string | null;
    institution_name: string | null;
    department: string | null;
    designation: string | null;
    approval_status: string;
    approved_at: string | null;
    rejection_reason: string | null;
    created_at: string;
    updated_at: string;
  } | null;
}

export interface TeacherDashboardData {
  teacher_id: string;
  institution_id: string | null;
  summary: {
    total_students: number;
    active_students: number;
    total_assessments_created: number;
    assessment_participation_count: number;
    completed_assessment_count: number;
    completion_rate_percent: number | null;
    average_score_percent: number | null;
    total_attempts: number;
    submitted_attempts: number;
    in_progress_attempts: number;
  };
  student_summaries: TeacherStudentSnapshot[];
  page: number;
  page_size: number;
  total_students_returned: number;
}

export interface TeacherStudentSnapshot {
  student_id: string;
  full_name: string | null;
  email: string | null;
  total_attempts: number;
  submitted_attempts: number;
  average_score_percent: number | null;
  best_score_percent: number | null;
  worst_score_percent: number | null;
  completed_assessment_count: number;
  last_activity_at: string | null;
  needs_attention: boolean;
}

export type QuestionType = 'mcq_single' | 'mcq_multi' | 'coding' | 'subjective';
export type QuestionStatus = 'draft' | 'pending_approval' | 'approved' | 'rejected' | 'archived';
export type QuestionVisibility = 'platform' | 'institution' | 'teacher_private';

export interface QuestionOptionData {
  id?: string;
  question_id?: string;
  text: string;
  is_correct: boolean;
  sort_order: number;
  explanation?: string | null;
}

export interface TeacherQuestionListItem {
  id: string;
  title: string;
  question_type: QuestionType;
  difficulty: string;
  category_id: string | null;
  category_name: string | null;
  visibility: QuestionVisibility;
  status: QuestionStatus;
  is_important: boolean;
  owner_type: string;
  owner_id: string | null;
  attempt_count: number;
  correct_rate: number;
  created_at: string;
  updated_at: string;
}

export interface TeacherQuestionDetail extends TeacherQuestionListItem {
  stem: string;
  explanation: string | null;
  estimated_time_seconds: number;
  points: number;
  version: number;
  is_current_version: boolean;
  usage_count: number;
  submitted_by: string | null;
  submitted_at: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  rejection_reason: string | null;
  options: QuestionOptionData[];
  test_cases: CodingTestCaseData[];
  tags: Array<Record<string, unknown>>;
}

export interface TeacherQuestionWrite {
  title: string;
  stem: string;
  explanation?: string | null;
  question_type: QuestionType;
  difficulty: 'easy' | 'medium' | 'hard';
  category_id?: string | null;
  estimated_time_seconds: number;
  points: number;
  is_important: boolean;
  visibility: QuestionVisibility;
  options?: QuestionOptionData[];
  test_cases?: CodingTestCaseData[];
  tag_ids?: string[];
}

export interface QuestionCategoryData {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  parent_id: string | null;
  path: string;
  level: number;
  sort_order: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface CodingTestCaseData {
  id?: string;
  question_id?: string;
  input_data: string;
  expected_output: string;
  test_case_type: 'sample' | 'hidden';
  sort_order: number;
  weight: number;
  time_limit_ms: number;
  memory_limit_mb: number;
  description?: string | null;
}

export type AssessmentStatus = 'draft' | 'active' | 'scheduled' | 'closed' | 'archived';
export interface TeacherAssessmentQuestion {
  id: string;
  question_id: string;
  order_index: number;
  points: number;
  is_skippable: boolean;
  question_title: string | null;
  question_type: QuestionType | null;
  difficulty: string | null;
  estimated_time_seconds: number | null;
}

export interface TeacherAssessment {
  id: string;
  title: string;
  description: string | null;
  assessment_type: string;
  status: AssessmentStatus;
  time_limit_seconds: number | null;
  shuffle_questions: boolean;
  shuffle_options: boolean;
  allow_negative_marking: boolean;
  negative_marking_value: number;
  visibility: QuestionVisibility;
  owner_type: string;
  owner_id: string | null;
  passing_score: number | null;
  max_score: number | null;
  attempt_count: number;
  average_score: number;
  created_at: string;
  updated_at: string;
  activated_at: string | null;
  closed_at: string | null;
  questions?: TeacherAssessmentQuestion[];
}

export interface TeacherAssessmentList {
  items: Array<Pick<TeacherAssessment, 'id' | 'title' | 'assessment_type' | 'status' | 'time_limit_seconds' | 'attempt_count' | 'average_score' | 'created_at'>>;
  total: number;
  page: number;
  page_size: number;
}

export interface AdminPlatformOverview {
  summary: {
    total_users: number;
    active_users: number;
    new_users_last_30_days: number;
    total_students: number;
    active_students: number;
    active_students_last_30_days: number;
    total_teachers: number;
    active_teachers: number;
    pending_teacher_approvals: number;
    total_admins: number;
    active_admins: number;
    total_institutions: number;
    active_institutions: number;
    total_questions: number;
    total_assessments: number;
    active_assessments: number;
    total_attempts: number;
    submitted_attempts: number;
    average_score_percent: number | null;
  };
}

export interface AdminInstitutionStat {
  institution_id: string;
  name: string;
  code: string;
  is_active: boolean;
  total_students: number;
  active_students_last_30_days: number;
  total_teachers: number;
  total_assessments: number;
  total_attempts: number;
  submitted_attempts: number;
  average_score_percent: number | null;
}

export interface AdminInstitutionAnalytics {
  items: AdminInstitutionStat[];
  total: number;
  page: number;
  page_size: number;
}

export interface AdminUser extends User {}

export interface AdminInstitution {
  id: string;
  name: string;
  code: string;
  email_domain: string | null;
  address: string | null;
  city: string | null;
  state: string | null;
  country: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export type Institution = AdminInstitution;

export interface AdminQuestion {
  id: string;
  title: string;
  question_type: QuestionType;
  difficulty: string;
  category_id: string | null;
  category_name: string | null;
  visibility: QuestionVisibility;
  status: QuestionStatus;
  is_important: boolean;
  owner_type: string;
  owner_id: string | null;
  attempt_count: number;
  correct_rate: number;
  created_at: string;
  updated_at: string;
}

export interface AssessmentAnalyticsItem {
  assessment_id: string;
  title: string;
  assessment_type: string;
  status: string;
  visibility: string;
  owner_type: string;
  owner_id: string | null;
  total_participants: number;
  total_attempts: number;
  submitted_attempts: number;
  average_score_percent: number | null;
  highest_score_percent: number | null;
  lowest_score_percent: number | null;
  completed_count: number;
  pending_evaluation_count: number;
  completion_rate_percent: number | null;
  correct_response_rate_percent: number | null;
  incorrect_response_rate_percent: number | null;
}

export interface AssessmentAnalyticsList {
  items: AssessmentAnalyticsItem[];
  total: number;
  page: number;
  page_size: number;
}

export interface StudentAnalyticsData {
  student_id: string;
  summary: TeacherStudentSnapshot;
  trend: Array<{
    occurred_at: string;
    assessment_id: string;
    assessment_title: string;
    score_percent: number | null;
    max_score: number | null;
    points_earned: number | null;
    status: string;
  }>;
  category_strengths: Array<{
    category_id: string | null;
    category_name: string | null;
    category_path: string | null;
    questions_attempted: number;
    questions_answered: number;
    questions_correct: number;
    questions_incorrect: number;
    accuracy_percent: number | null;
  }>;
  total_trend_points: number;
  page: number;
  page_size: number;
}

export interface QuestionPerformanceData {
  assessment_id: string;
  assessment_title: string;
  items: Array<{
    question_id: string;
    question_title: string;
    question_type: string;
    difficulty: string;
    category_id: string | null;
    category_name: string | null;
    total_answers: number;
    correct_answers: number;
    incorrect_answers: number;
    correct_rate_percent: number | null;
    incorrect_rate_percent: number | null;
  }>;
  total_questions: number;
  total_answers: number;
  overall_correct_rate_percent: number | null;
  overall_incorrect_rate_percent: number | null;
}

const DEFAULT_API_TIMEOUT_MS = 15000;

export interface ApiRequestOptions extends RequestInit {
  timeoutMs?: number;
}

export class ApiTimeoutError extends Error {
  constructor(endpoint: string, timeoutMs: number) {
    super(`Request to ${endpoint} timed out after ${timeoutMs}ms`);
    this.name = 'ApiTimeoutError';
  }
}

export class ApiService {
  private baseUrl: string;
  private token: string | null = null;

  constructor(
    baseUrl: string = API_BASE_URL,
    private readonly defaultTimeoutMs: number = DEFAULT_API_TIMEOUT_MS
  ) {
    if (!Number.isFinite(defaultTimeoutMs) || defaultTimeoutMs <= 0) {
      throw new RangeError('defaultTimeoutMs must be a positive finite number');
    }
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
    options: ApiRequestOptions = {}
  ): Promise<T> {
    const timeoutMs = options.timeoutMs ?? this.defaultTimeoutMs;
    if (!Number.isFinite(timeoutMs) || timeoutMs <= 0) {
      throw new RangeError('timeoutMs must be a positive finite number');
    }
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
      ...options.headers,
    };

    if (this.token) {
      (headers as Record<string, string>)['Authorization'] = `Bearer ${this.token}`;
    }

    const callerSignal = options.signal;
    const controller = new AbortController();
    let timedOut = false;
    const onCallerAbort = () => controller.abort(callerSignal?.reason);
    if (callerSignal?.aborted) {
      onCallerAbort();
    } else {
      callerSignal?.addEventListener('abort', onCallerAbort, { once: true });
    }
    const timeoutId = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);
    const fetchOptions = Object.fromEntries(
      Object.entries(options).filter(([key]) => key !== 'timeoutMs' && key !== 'signal')
    ) as RequestInit;

    try {
      const response = await fetch(`${this.baseUrl}${endpoint}`, {
        ...fetchOptions,
        headers,
        signal: controller.signal,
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

      return await response.json();
    } catch (error) {
      if (timedOut) {
        throw new ApiTimeoutError(endpoint, timeoutMs);
      }
      throw error;
    } finally {
      clearTimeout(timeoutId);
      callerSignal?.removeEventListener('abort', onCallerAbort);
    }
  }

  // Health check
  async healthCheck(signal?: AbortSignal): Promise<HealthResponse> {
    return this.request<HealthResponse>('/health', { method: 'GET', signal });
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
    const [progress, categories, xp, streak, attempts, activity, earnedAchievements] = await Promise.all([
      this.request<{ questions_attempted: number; questions_answered: number; questions_correct: number; accuracy: number | null; completed_assessments: number; avg_assessment_score: number | null }>('/gamification/progress/summary', { method: 'GET' }),
      this.request<{ items: Array<{ category_id: string | null; category_name: string | null; category_path: string | null; questions_attempted: number; questions_answered: number; questions_correct: number; accuracy: number | null }> }>('/gamification/progress/categories', { method: 'GET' }),
      this.request<{ total_xp: number; level: number; xp_to_next_level: number; level_up_threshold: number }>('/gamification/xp', { method: 'GET' }),
      this.request<{ current_streak: number; longest_streak: number; last_active_date: string | null }>('/gamification/streak', { method: 'GET' }),
      this.request<{ items: Array<{ id: string; assessment_id: string; assessment_title: string; assessment_type: string; status: string; score: number | null; percentage: number | null; passed: boolean | null; started_at: string | null; submitted_at: string | null; time_spent_seconds: number }> }>('/my/attempts?page=1&page_size=5', { method: 'GET' }),
      this.request<{ items: Array<{ id: string; reward_type: string; title: string; description: string | null; amount: number | null; source_type: string | null; source_id: string | null; created_at: string }> }>('/gamification/rewards/history?page=1&page_size=10', { method: 'GET' }),
      this.request<Array<{ id: string; unlocked_at: string; achievement: { title: string; description: string | null; badge: { slug: string; icon: string | null } | null } | null }>>('/gamification/achievements/earned', { method: 'GET' }),
    ]);
    return {
      student,
      progress,
      categories: categories.items,
      xp,
      streak: { current_streak: streak.current_streak, longest_streak: streak.longest_streak, last_active_date: streak.last_active_date },
      recent_assessments: attempts.items,
      recent_activity: activity.items,
      badges: earnedAchievements.map(item => ({
        id: item.id,
        slug: item.achievement?.badge?.slug || item.id,
        title: item.achievement?.title || 'Achievement unlocked',
        description: item.achievement?.description || null,
        icon: item.achievement?.badge?.icon || null,
        unlocked_at: item.unlocked_at,
      })),
    };
  }

  async getLearningRoadmap(): Promise<LearningRoadmapData> {
    return this.request<LearningRoadmapData>('/gamification/roadmap', { method: 'GET' });
  }

  async getLeaderboard(scope: 'global' | 'institution' = 'global', page = 1, pageSize = 20, period: 'all' | 'weekly' | 'monthly' = 'all'): Promise<LeaderboardData> {
    const params = new URLSearchParams({ scope, period, page: String(page), page_size: String(pageSize) });
    return this.request<LeaderboardData>(`/gamification/leaderboard?${params.toString()}`, { method: 'GET' });
  }

  // Personalized learning
  async getLearningStatus(): Promise<LearningStatusData> {
    return this.request<LearningStatusData>('/learning/status', { method: 'GET' });
  }

  async activateLearning(): Promise<LearningStatusData> {
    return this.request<LearningStatusData>('/learning/activate', { method: 'POST' });
  }

  async pauseLearning(): Promise<LearningStatusData> {
    return this.request<LearningStatusData>('/learning/pause', { method: 'POST' });
  }

  async resumeLearning(): Promise<LearningStatusData> {
    return this.request<LearningStatusData>('/learning/resume', { method: 'POST' });
  }

  async completeDiagnostic(): Promise<LearningStatusData> {
    return this.request<LearningStatusData>('/learning/diagnostic/complete', { method: 'POST' });
  }

  async getTodayLearningSession(mode: 'daily' | 'practice' | 'challenge' | 'revision' = 'daily'): Promise<LearningSessionData> {
    return this.request<LearningSessionData>(`/learning/sessions/today?mode=${mode}`, { method: 'GET' });
  }

  async createLearningSession(mode: 'daily' | 'practice' | 'challenge' | 'revision'): Promise<LearningSessionData> {
    return this.request<LearningSessionData>('/learning/sessions', { method: 'POST', body: JSON.stringify({ mode }) });
  }

  async getLearningSession(sessionId: string): Promise<LearningSessionData> {
    return this.request<LearningSessionData>(`/learning/sessions/${encodeURIComponent(sessionId)}`, { method: 'GET' });
  }

  async submitLearningAnswer(sessionId: string, questionId: string, selectedOptionIds: string[], timeSpentSeconds = 0): Promise<LearningAnswerResult> {
    return this.request<LearningAnswerResult>(`/learning/sessions/${encodeURIComponent(sessionId)}/answer`, {
      method: 'POST',
      body: JSON.stringify({ question_id: questionId, selected_option_ids: selectedOptionIds, time_spent_seconds: timeSpentSeconds }),
    });
  }

  async completeLearningSession(sessionId: string): Promise<LearningCompleteResult> {
    return this.request<LearningCompleteResult>(`/learning/sessions/${encodeURIComponent(sessionId)}/complete`, { method: 'POST' });
  }

  async getLearningHistory(limit = 10): Promise<{ items: LearningSessionData[]; total: number }> {
    return this.request<{ items: LearningSessionData[]; total: number }>(`/learning/sessions/history?limit=${limit}`, { method: 'GET' });
  }

  // Competitions, daily challenges and weekly missions
  async getCompetitions(kind?: string): Promise<{ items: CompetitionSummaryData[]; total: number }> {
    const query = kind ? `?kind=${encodeURIComponent(kind)}` : '';
    return this.request<{ items: CompetitionSummaryData[]; total: number }>(`/competitions${query}`, { method: 'GET' });
  }

  async getCompetition(competitionId: string): Promise<CompetitionDetailData> {
    return this.request<CompetitionDetailData>(`/competitions/${encodeURIComponent(competitionId)}`, { method: 'GET' });
  }

  async joinCompetition(competitionId: string): Promise<{ participant_id: string; competition_id: string; status: string }> {
    return this.request<{ participant_id: string; competition_id: string; status: string }>(`/competitions/${encodeURIComponent(competitionId)}/join`, { method: 'POST' });
  }

  async submitCompetitionAnswer(competitionId: string, questionId: string, selectedOptionIds: string[]): Promise<{ question_id: string; is_correct: boolean; points_earned: number; score: number; answered_count: number; correct_count: number; total_questions: number }> {
    return this.request(`/competitions/${encodeURIComponent(competitionId)}/answer`, {
      method: 'POST',
      body: JSON.stringify({ question_id: questionId, selected_option_ids: selectedOptionIds }),
    });
  }

  async completeCompetition(competitionId: string): Promise<CompetitionCompleteResult> {
    return this.request<CompetitionCompleteResult>(`/competitions/${encodeURIComponent(competitionId)}/complete`, { method: 'POST' });
  }

  async getCompetitionLeaderboard(competitionId: string): Promise<{ competition_id: string; items: Array<{ rank: number; student_id: string; display_name: string; score: number; correct_count: number; is_current_student: boolean }>; total_participants: number }> {
    return this.request(`/competitions/${encodeURIComponent(competitionId)}/leaderboard`, { method: 'GET' });
  }

  async getCompetitionHistory(limit = 20): Promise<{ ranking_history: RankingHistoryData[]; rewards: Array<{ id: string; reward_type: string; title: string; description: string | null; amount: number | null; source_type: string | null; created_at: string | null }> }> {
    return this.request(`/competitions/me/history?limit=${limit}`, { method: 'GET' });
  }

  async getTeacherProfile(): Promise<TeacherProfileData> {
    return this.request<TeacherProfileData>('/profiles/teacher/me', { method: 'GET' });
  }

  async getAdminOverview(): Promise<AdminPlatformOverview> {
    return this.request<AdminPlatformOverview>('/admin/overview', { method: 'GET' });
  }

  async getAdminInstitutionAnalytics(page = 1, pageSize = 20): Promise<AdminInstitutionAnalytics> {
    return this.request<AdminInstitutionAnalytics>(`/admin/analytics/institutions?page=${page}&page_size=${pageSize}`, { method: 'GET' });
  }

  async listAdminUsers(options: { role?: string; status?: string; skip?: number; limit?: number } = {}): Promise<AdminUser[]> {
    const params = new URLSearchParams();
    if (options.role) params.set('role', options.role);
    if (options.status) params.set('status', options.status);
    params.set('skip', String(options.skip ?? 0));
    params.set('limit', String(options.limit ?? 100));
    return this.request<AdminUser[]>(`/users/?${params.toString()}`, { method: 'GET' });
  }

  async updateAdminUser(userId: string, data: { full_name?: string; email?: string; status?: string; is_verified?: boolean; is_superuser?: boolean }): Promise<AdminUser> {
    return this.request<AdminUser>(`/users/${encodeURIComponent(userId)}`, { method: 'PATCH', body: JSON.stringify(data) });
  }

  async changeAdminUserRole(userId: string, role: AdminUser['role']): Promise<AdminUser> {
    return this.request<AdminUser>(`/users/${encodeURIComponent(userId)}/role`, { method: 'PATCH', body: JSON.stringify({ role }) });
  }

  async approveAdminTeacher(userId: string): Promise<RegistrationResponse> {
    return this.request<RegistrationResponse>(`/users/${encodeURIComponent(userId)}/approve-teacher`, { method: 'POST' });
  }

  async rejectAdminTeacher(userId: string, reason: string): Promise<RegistrationResponse> {
    const params = new URLSearchParams({ reason });
    return this.request<RegistrationResponse>(`/users/${encodeURIComponent(userId)}/reject-teacher?${params.toString()}`, { method: 'POST' });
  }

  async listAdminInstitutions(options: { is_active?: boolean; skip?: number; limit?: number } = {}): Promise<AdminInstitution[]> {
    const params = new URLSearchParams();
    if (options.is_active !== undefined) params.set('is_active', String(options.is_active));
    params.set('skip', String(options.skip ?? 0));
    params.set('limit', String(options.limit ?? 100));
    return this.request<AdminInstitution[]>(`/institutions/?${params.toString()}`, { method: 'GET' });
  }

  async createAdminInstitution(data: Omit<AdminInstitution, 'id' | 'is_active' | 'created_at' | 'updated_at'>): Promise<AdminInstitution> {
    return this.request<AdminInstitution>('/institutions/', { method: 'POST', body: JSON.stringify(data) });
  }

  async updateAdminInstitution(institutionId: string, data: Partial<Omit<AdminInstitution, 'id' | 'created_at' | 'updated_at'>>): Promise<AdminInstitution> {
    return this.request<AdminInstitution>(`/institutions/${encodeURIComponent(institutionId)}`, { method: 'PATCH', body: JSON.stringify(data) });
  }

  async listAdminQuestions(options: { page?: number; pageSize?: number; status?: QuestionStatus; search?: string } = {}): Promise<AdminQuestion[]> {
    const params = new URLSearchParams({ page: String(options.page ?? 1), page_size: String(options.pageSize ?? 50) });
    if (options.status) params.append('status', options.status);
    if (options.search?.trim()) params.set('q', options.search.trim());
    return this.request<AdminQuestion[]>(`/questions/?${params.toString()}`, { method: 'GET' });
  }

  async approveAdminQuestion(questionId: string): Promise<TeacherQuestionDetail> {
    return this.request<TeacherQuestionDetail>(`/questions/${encodeURIComponent(questionId)}/approve`, { method: 'POST' });
  }

  async rejectAdminQuestion(questionId: string, reason: string): Promise<TeacherQuestionDetail> {
    return this.request<TeacherQuestionDetail>(`/questions/${encodeURIComponent(questionId)}/reject`, { method: 'POST', body: JSON.stringify({ action: 'reject', reason }) });
  }

  async getTeacherDashboard(page = 1, pageSize = 20): Promise<TeacherDashboardData> {
    return this.request<TeacherDashboardData>(`/analytics/dashboard?page=${page}&page_size=${pageSize}`, { method: 'GET' });
  }

  async listTeacherQuestions(options: {
    page?: number;
    pageSize?: number;
    search?: string;
    status?: QuestionStatus;
    questionType?: QuestionType;
    difficulty?: string;
  } = {}, signal?: AbortSignal): Promise<TeacherQuestionListItem[]> {
    const params = new URLSearchParams({ page: String(options.page ?? 1), page_size: String(options.pageSize ?? 50) });
    if (options.search?.trim()) params.set('q', options.search.trim());
    if (options.status) params.append('status', options.status);
    if (options.questionType) params.append('question_type', options.questionType);
    if (options.difficulty) params.append('difficulty', options.difficulty);
    return this.request<TeacherQuestionListItem[]>(`/questions/?${params.toString()}`, { method: 'GET', signal });
  }

  async getTeacherQuestion(questionId: string): Promise<TeacherQuestionDetail> {
    return this.request<TeacherQuestionDetail>(`/questions/${encodeURIComponent(questionId)}`, { method: 'GET' });
  }

  async createTeacherQuestion(data: TeacherQuestionWrite): Promise<TeacherQuestionDetail> {
    return this.request<TeacherQuestionDetail>('/questions/', { method: 'POST', body: JSON.stringify(data) });
  }

  async updateTeacherQuestion(questionId: string, data: Partial<TeacherQuestionWrite>): Promise<TeacherQuestionDetail> {
    return this.request<TeacherQuestionDetail>(`/questions/${encodeURIComponent(questionId)}`, { method: 'PATCH', body: JSON.stringify(data) });
  }

  async deleteTeacherQuestion(questionId: string): Promise<void> {
    await this.request<void>(`/questions/${encodeURIComponent(questionId)}`, { method: 'DELETE' });
  }

  async submitTeacherQuestion(questionId: string): Promise<TeacherQuestionDetail> {
    return this.request<TeacherQuestionDetail>(`/questions/${encodeURIComponent(questionId)}/submit`, { method: 'POST' });
  }

  async listQuestionCategories(): Promise<QuestionCategoryData[]> {
    return this.request<QuestionCategoryData[]>('/questions/categories?is_active=true&limit=500', { method: 'GET' });
  }

  async addQuestionTestCase(questionId: string, testCase: Omit<CodingTestCaseData, 'id' | 'question_id'>): Promise<CodingTestCaseData> {
    return this.request<CodingTestCaseData>(`/questions/${encodeURIComponent(questionId)}/test-cases`, { method: 'POST', body: JSON.stringify(testCase) });
  }

  async updateQuestionTestCase(testCaseId: string, testCase: Partial<CodingTestCaseData>): Promise<CodingTestCaseData> {
    return this.request<CodingTestCaseData>(`/questions/test-cases/${encodeURIComponent(testCaseId)}`, { method: 'PATCH', body: JSON.stringify(testCase) });
  }

  async deleteQuestionTestCase(testCaseId: string): Promise<void> {
    await this.request<void>(`/questions/test-cases/${encodeURIComponent(testCaseId)}`, { method: 'DELETE' });
  }

  async addQuestionOption(questionId: string, option: QuestionOptionData): Promise<QuestionOptionData> {
    return this.request<QuestionOptionData>(`/questions/${encodeURIComponent(questionId)}/options`, { method: 'POST', body: JSON.stringify(option) });
  }

  async updateQuestionOption(optionId: string, option: Partial<QuestionOptionData>): Promise<QuestionOptionData> {
    return this.request<QuestionOptionData>(`/questions/options/${encodeURIComponent(optionId)}`, { method: 'PATCH', body: JSON.stringify(option) });
  }

  async deleteQuestionOption(optionId: string): Promise<void> {
    await this.request<void>(`/questions/options/${encodeURIComponent(optionId)}`, { method: 'DELETE' });
  }

  async listTeacherAssessments(options: {
    page?: number;
    pageSize?: number;
    search?: string;
    status?: AssessmentStatus;
  } = {}): Promise<TeacherAssessmentList> {
    const params = new URLSearchParams({ page: String(options.page ?? 1), page_size: String(options.pageSize ?? 50) });
    if (options.search?.trim()) params.set('q', options.search.trim());
    if (options.status) params.append('status', options.status);
    return this.request<TeacherAssessmentList>(`/assessments?${params.toString()}`, { method: 'GET' });
  }

  async getTeacherAssessment(assessmentId: string): Promise<TeacherAssessment> {
    const encodedId = encodeURIComponent(assessmentId);
    const [assessment, questions] = await Promise.all([
      this.request<TeacherAssessment>(`/assessments/${encodedId}`, { method: 'GET' }),
      this.request<TeacherAssessmentQuestion[]>(`/assessments/${encodedId}/questions`, { method: 'GET' }),
    ]);
    return { ...assessment, questions };
  }

  async getTeacherAssessmentQuestions(assessmentId: string): Promise<TeacherAssessmentQuestion[]> {
    return this.request<TeacherAssessmentQuestion[]>(`/assessments/${encodeURIComponent(assessmentId)}/questions`, { method: 'GET' });
  }

  async createTeacherAssessment(data: {
    title: string;
    description?: string | null;
    assessment_type: string;
    time_limit_seconds?: number | null;
    shuffle_questions: boolean;
    shuffle_options: boolean;
    allow_negative_marking: boolean;
    negative_marking_value: number;
    visibility: QuestionVisibility;
    passing_score?: number | null;
    question_ids: string[];
  }): Promise<TeacherAssessment> {
    return this.request<TeacherAssessment>('/assessments', { method: 'POST', body: JSON.stringify(data) });
  }

  async updateTeacherAssessment(assessmentId: string, data: Partial<TeacherAssessment> & { question_ids?: string[] }): Promise<TeacherAssessment> {
    return this.request<TeacherAssessment>(`/assessments/${encodeURIComponent(assessmentId)}`, { method: 'PATCH', body: JSON.stringify(data) });
  }

  async publishTeacherAssessment(assessmentId: string): Promise<TeacherAssessment> {
    return this.request<TeacherAssessment>(`/assessments/${encodeURIComponent(assessmentId)}/publish`, { method: 'POST' });
  }

  async closeTeacherAssessment(assessmentId: string): Promise<TeacherAssessment> {
    return this.request<TeacherAssessment>(`/assessments/${encodeURIComponent(assessmentId)}/close`, { method: 'POST' });
  }

  async getTeacherAssessmentAnalytics(page = 1, pageSize = 50): Promise<AssessmentAnalyticsList> {
    return this.request<AssessmentAnalyticsList>(`/analytics/assessments?page=${page}&page_size=${pageSize}`, { method: 'GET' });
  }

  async getTeacherStudentAnalytics(studentId: string, page = 1, pageSize = 20): Promise<StudentAnalyticsData> {
    return this.request<StudentAnalyticsData>(`/analytics/students/${encodeURIComponent(studentId)}/analytics?page=${page}&page_size=${pageSize}`, { method: 'GET' });
  }

  async getTeacherClassAnalytics(classIdentifier: string, page = 1, pageSize = 20): Promise<{
    summary: Record<string, unknown>;
    student_comparison: TeacherStudentSnapshot[];
    category_performances: StudentAnalyticsData['category_strengths'];
    page: number;
    page_size: number;
    total_students_returned: number;
  }> {
    return this.request(`/analytics/classes/${encodeURIComponent(classIdentifier)}/analytics?page=${page}&page_size=${pageSize}`, { method: 'GET' });
  }

  async getTeacherQuestionPerformance(assessmentId: string): Promise<QuestionPerformanceData> {
    return this.request<QuestionPerformanceData>(`/analytics/assessments/${encodeURIComponent(assessmentId)}/questions/performance`, { method: 'GET' });
  }

  // Coding practice endpoints

  /** Fetch coding problem list for dashboard (filtered by difficulty/topic) */
  async fetchCodingQuestions(opts: {
    difficulty?: string | null;
    topic?: string | null;
    limit?: number;
    offset?: number;
  } = {}, signal?: AbortSignal): Promise<CodingProblemSummary[]> {
    const params = new URLSearchParams();
    if (opts.difficulty) params.set('difficulty', opts.difficulty);
    if (opts.topic) params.set('topic', opts.topic);
    if (opts.limit) params.set('limit', String(opts.limit));
    if (opts.offset) params.set('offset', String(opts.offset));
    return this.request<CodingProblemSummary[]>(`/coding/problems?${params.toString()}`, { method: 'GET', signal });
  }

  /** Fetch full coding question detail by ID */
  async fetchCodingQuestion(questionId: string, signal?: AbortSignal): Promise<CodingQuestionDetail> {
    return this.request<CodingQuestionDetail>(`/coding/questions/${encodeURIComponent(questionId)}`, { method: 'GET', signal });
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
  async getExecutionResult(submissionId: string, signal?: AbortSignal): Promise<ExecutionResult> {
    return this.request<ExecutionResult>(`/coding/submissions/${encodeURIComponent(submissionId)}/result`, { method: 'GET', signal });
  }

  /** Fetch submission history for a question */
  async getSubmissionHistory(questionId: string, signal?: AbortSignal): Promise<SubmissionRecord[]> {
    return this.request<SubmissionRecord[]>(`/coding/submissions?question_id=${encodeURIComponent(questionId)}`, { method: 'GET', signal });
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
