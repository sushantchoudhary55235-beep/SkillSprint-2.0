import { useEffect, useState, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import './TestingPage.css';

// Types
interface AssessmentListInfo {
  id: string;
  title: string;
  assessment_type: string;
  status: string;
  time_limit_seconds: number | null;
  attempt_count: number;
  average_score: number;
  created_at: string;
}

interface AssessmentListResponse {
  items: AssessmentListInfo[];
  total: number;
  page: number;
  page_size: number;
}

interface AssessmentDetails {
  id: string;
  title: string;
  description: string | null;
  assessment_type: string;
  status: string;
  time_limit_seconds: number | null;
  passing_score: number | null;
  max_score: number | null;
  attempt_count: number;
  average_score: number;
}

interface AttemptStartResponse {
  id: string;
  assessment_id: string;
  assessment_title: string;
  status: string;
  time_limit_seconds: number | null;
  started_at: string;
}

interface QuestionOption {
  id: string;
  text: string;
  sort_order: number;
}

interface CodingTestCase {
  id: string;
  input_data: string;
  test_case_type: string;
  description: string | null;
}

interface QuestionData {
  id: string;
  title: string;
  stem: string;
  explanation: string | null;
  question_type: string;
  difficulty: string;
  category_id: string | null;
  estimated_time_seconds: number;
  points: number;
  is_important: boolean;
  options: QuestionOption[];
  test_cases: CodingTestCase[];
}

interface AttemptQuestionResponse {
  question_index: number;
  question: QuestionData;
  points: number;
  is_skippable: boolean;
  time_limit_seconds: number | null;
}

interface AttemptSubmitResponse {
  id: string;
  assessment_id: string;
  assessment_title: string;
  status: string;
  started_at: string | null;
  submitted_at: string | null;
  time_spent_seconds: number;
}

interface AttemptAnswerSubmitResponse {
  question_id: string;
  is_correct: boolean;
  score: number;
  points_earned: number;
  scoring_details: Record<string, unknown>;
}

interface AttemptHistoryItem {
  id: string;
  assessment_id: string;
  assessment_title: string;
  assessment_type: string;
  status: string;
  score: number | null;
  points_earned: number | null;
  max_score: number | null;
  percentage: number | null;
  passed: boolean | null;
  time_spent_seconds: number;
  started_at: string | null;
  submitted_at: string | null;
  total_questions: number;
  answered_questions: number;
}

interface AttemptHistoryResponse {
  items: AttemptHistoryItem[];
  total: number;
  page: number;
  page_size: number;
}

interface AttemptQuestionResult {
  question_id: string;
  question_title: string | null;
  question_type: string | null;
  points: number;
  is_correct: boolean | null;
  points_earned: number | null;
  answer_data: Record<string, unknown> | null;
}

interface AttemptDetail {
  id: string;
  assessment_id: string;
  assessment_title: string;
  status: string;
  total_questions: number;
  answered_questions: number;
  unanswered_questions: number;
  correct_answers: number;
  incorrect_answers: number;
  score: number | null;
  points_earned: number | null;
  max_score: number | null;
  percentage: number | null;
  accuracy: number | null;
  passed: boolean | null;
  time_spent_seconds: number;
  question_results: AttemptQuestionResult[];
}

// State types
type ViewState = 'list' | 'details' | 'test' | 'results' | 'history' | 'attempt-detail';

const formatDuration = (seconds: number | null): string => {
  if (!seconds) return 'Untimed';
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const secs = seconds % 60;
  if (hours > 0) {
    return `${hours}h ${minutes}m`;
  }
  if (minutes > 0) {
    return `${minutes}m ${secs}s`;
  }
  return `${secs}s`;
};

const formatTime = (seconds: number): string => {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const secs = seconds % 60;
  return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
};

const getTypeLabel = (type: string): string => {
  switch (type) {
    case 'mock_test': return 'Mock Test';
    case 'practice_test': return 'Practice Test';
    case 'diagnostic': return 'Diagnostic';
    case 'topic_test': return 'Topic Test';
    default: return type;
  }
};

const getStatusLabel = (status: string): string => {
  switch (status) {
    case 'active': return 'Active';
    case 'draft': return 'Draft';
    case 'closed': return 'Closed';
    case 'scheduled': return 'Scheduled';
    case 'archived': return 'Archived';
    default: return status;
  }
};

// Main component
export function TestingPage() {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  const [view, setView] = useState<ViewState>('list');
  const [selectedAssessment, setSelectedAssessment] = useState<AssessmentDetails | null>(null);
  const [assessments, setAssessments] = useState<AssessmentListInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Test state
  const [attempt, setAttempt] = useState<AttemptStartResponse | null>(null);
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
  const [currentQuestion, setCurrentQuestion] = useState<AttemptQuestionResponse | null>(null);
  const [answers, setAnswers] = useState<Record<string, { selected_option_ids: string[]; text?: string }>>({});
  const [timeRemaining, setTimeRemaining] = useState<number | null>(null);
  const [testLoading, setTestLoading] = useState(false);
  const [testError, setTestError] = useState<string | null>(null);
  const [showSubmitConfirm, setShowSubmitConfirm] = useState(false);
  const [attemptHistory, setAttemptHistory] = useState<AttemptHistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [attemptDetail, setAttemptDetail] = useState<AttemptDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const timeLimitRef = useRef<number | null>(null);
  const timerRef = useRef<number | null>(null);

  const fetchAssessments = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await api.request<AssessmentListResponse>('/assessments', {
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
      });
      setAssessments(response.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load assessments');
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchAssessmentDetails = useCallback(async (assessmentId: string) => {
    try {
      const response = await api.request<AssessmentDetails>(`/assessments/${assessmentId}`, {
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
      });
      setSelectedAssessment({
        ...response,
        assessment_type: response.assessment_type,
        status: response.status,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load assessment details');
    }
  }, []);

  const startAttempt = useCallback(async (assessmentId: string) => {
    try {
      setTestLoading(true);
      setTestError(null);
      const response = await api.request<AttemptStartResponse>(
        `/assessments/${assessmentId}/attempts/start`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({}),
        }
      );
      setAttempt(response);
      setCurrentQuestionIndex(0);
      setAnswers({});
      if (response.time_limit_seconds) {
        timeLimitRef.current = response.time_limit_seconds;
        setTimeRemaining(response.time_limit_seconds);
        startTimer();
      } else {
        timeLimitRef.current = null;
        setTimeRemaining(null);
      }
      // Fetch first question
      await fetchQuestion(0);
      setView('test');
    } catch (err) {
      setTestError(err instanceof Error ? err.message : 'Failed to start assessment');
    } finally {
      setTestLoading(false);
    }
  }, []);

  const startTimer = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
    }
    timerRef.current = window.setInterval(() => {
      setTimeRemaining((prev) => {
        if (prev === null || prev <= 0) {
          if (timerRef.current) {
            clearInterval(timerRef.current);
          }
          handleTimeExpired();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
  };

  const stopTimer = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  };

  const handleTimeExpired = async () => {
    if (attempt) {
      try {
        await api.request(`/attempts/${attempt.id}/submit`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ action: 'submit' }),
        });
        setView('results');
        await fetchResults(attempt!.id);
      } catch (err) {
        console.error('Time expiration submission failed:', err);
      }
    }
  };

  const fetchQuestion = useCallback(async (index: number) => {
    if (!attempt) return;
    try {
      const response = await api.request<AttemptQuestionResponse>(
        `/attempts/${attempt.id}/questions/${index}`,
        {
          method: 'GET',
          headers: { 'Content-Type': 'application/json' },
        }
      );
      setCurrentQuestion(response);
      setCurrentQuestionIndex(index);
    } catch (err) {
      setTestError(err instanceof Error ? err.message : 'Failed to load question');
    }
  }, [attempt]);


  const submitAttempt = useCallback(async (action: 'submit' | 'abandon') => {
    try {
      if (!attempt) return;
      stopTimer();
      
      // Submit all saved answers first
      const answerPromises = Object.entries(answers).map(([questionId, answerData]) => {
        return api.request<AttemptAnswerSubmitResponse>(`/attempts/answer`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            question_id: questionId,
            answer_data: answerData,
          }),
        }).catch(err => console.error(`Failed to submit answer for question ${questionId}:`, err));
      });
      
      await Promise.allSettled(answerPromises);
      
      await api.request<AttemptSubmitResponse>(
        `/attempts/${attempt.id}/submit`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ action }),
        }
      );
      if (action === 'submit') {
        setView('results');
        await fetchResults(attempt.id);
      } else {
        setView('list');
        setSelectedAssessment(null);
        setAttempt(null);
        fetchAssessments();
      }
    } catch (err) {
      setTestError(err instanceof Error ? err.message : 'Failed to submit attempt');
    }
  }, [attempt, fetchAssessments, answers]);

  const fetchResults = useCallback(async (attemptId: string) => {
    try {
      const response = await api.request<AttemptDetail>(`/attempts/${attemptId}`, {
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
      });
      setAttemptDetail(response);
    } catch (err) {
      console.error('Failed to fetch results:', err);
    }
  }, []);

  const fetchAttemptHistory = useCallback(async () => {
    try {
      setHistoryLoading(true);
      const response = await api.request<AttemptHistoryResponse>('/assessments/my/attempts', {
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
      });
      setAttemptHistory(response.items);
    } catch (err) {
      console.error('Failed to fetch attempt history:', err);
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  const viewAttemptDetail = useCallback(async (attemptId: string) => {
    try {
      setDetailLoading(true);
      const response = await api.request<AttemptDetail>(`/attempts/${attemptId}`, {
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
      });
      setAttemptDetail(response);
      setView('attempt-detail');
    } catch (err) {
      console.error('Failed to fetch attempt detail:', err);
    } finally {
      setDetailLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!isAuthenticated) {
      navigate('/login');
      return;
    }
    fetchAssessments();
    fetchAttemptHistory();
  }, [isAuthenticated, navigate, fetchAssessments, fetchAttemptHistory]);

  useEffect(() => {
    return () => {
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
    };
  }, []);

  // Render helpers
  const renderList = () => {
    if (loading) {
      return (
        <div className="testing-loading" role="status" aria-live="polite">
          <div className="loading-spinner" aria-hidden="true"></div>
          <p>Loading assessments...</p>
        </div>
      );
    }

    if (error) {
      return (
        <div className="testing-error" role="alert">
          <p>{error}</p>
          <button onClick={fetchAssessments} className="btn btn-secondary">
            Retry
          </button>
        </div>
      );
    }

    const activeAssessments = assessments.filter(
      (a) => a.status === 'active' && (a.assessment_type === 'mock_test' || a.assessment_type === 'diagnostic')
    );

    if (activeAssessments.length === 0) {
      return (
        <div className="testing-empty">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M9 11l3 3L22 4"/>
            <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
          </svg>
          <h3>No tests available</h3>
          <p>Check back later for available mock or diagnostic tests, or contact your instructor.</p>
        </div>
      );
    }

    return (
      <div className="assessments-grid">
        {activeAssessments.map((assessment) => (
          <article key={assessment.id} className="assessment-card">
            <div className="assessment-card-header">
              <span className="assessment-type-badge">{getTypeLabel(assessment.assessment_type)}</span>
              <span className={`assessment-status-badge status-${assessment.status}`}>
                {getStatusLabel(assessment.status)}
              </span>
            </div>
            <h3 className="assessment-title">{assessment.title}</h3>
            <div className="assessment-meta">
              <div className="meta-item">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <circle cx="12" cy="12" r="10"/>
                  <polyline points="12 6 12 12 16 14"/>
                </svg>
                <span>{formatDuration(assessment.time_limit_seconds)}</span>
              </div>
              <div className="meta-item">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M9 11l3 3L22 4"/>
                </svg>
                <span>{assessment.attempt_count} attempts</span>
              </div>
              {assessment.average_score > 0 && (
                <div className="meta-item">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                    <polyline points="14 2 14 8 20 8"/>
                  </svg>
                  <span>{assessment.average_score.toFixed(1)}% avg</span>
                </div>
              )}
            </div>
            <div className="assessment-actions">
              <button
                className="btn btn-primary"
                onClick={() => {
                  fetchAssessmentDetails(assessment.id);
                  setView('details');
                }}
              >
                View Details
              </button>
            </div>
          </article>
        ))}
      </div>
    );
  };

  const renderDetails = () => {
    if (!selectedAssessment) return null;

    const canStart = selectedAssessment.status === 'active';

    return (
      <div className="assessment-details">
        <button
          className="btn btn-ghost"
          onClick={() => {
            setView('list');
            setSelectedAssessment(null);
          }}
          aria-label="Back to assessment list"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <line x1="19" y1="12" x2="5" y2="12"/>
            <polyline points="12 19 5 12 12 5"/>
          </svg>
          Back
        </button>

        <div className="details-header">
          <span className="assessment-type-badge">{getTypeLabel(selectedAssessment.assessment_type)}</span>
          <span className={`assessment-status-badge status-${selectedAssessment.status}`}>
            {getStatusLabel(selectedAssessment.status)}
          </span>
        </div>

        <h1 className="details-title">{selectedAssessment.title}</h1>

        {selectedAssessment.description && (
          <p className="details-description">{selectedAssessment.description}</p>
        )}

        <div className="details-stats">
          <div className="stat-card">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <circle cx="12" cy="12" r="10"/>
              <polyline points="12 6 12 12 16 14"/>
            </svg>
            <div className="stat-info">
              <span className="stat-value">{formatDuration(selectedAssessment.time_limit_seconds)}</span>
              <span className="stat-label">Duration</span>
            </div>
          </div>
          <div className="stat-card">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M9 11l3 3L22 4"/>
            </svg>
            <div className="stat-info">
              <span className="stat-value">{selectedAssessment.attempt_count}</span>
              <span className="stat-label">Total Attempts</span>
            </div>
          </div>
          {selectedAssessment.average_score > 0 && (
            <div className="stat-card">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                <polyline points="14 2 14 8 20 8"/>
              </svg>
              <div className="stat-info">
                <span className="stat-value">{selectedAssessment.average_score.toFixed(1)}%</span>
                <span className="stat-label">Average Score</span>
              </div>
            </div>
          )}
          {selectedAssessment.passing_score && (
            <div className="stat-card">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
                <polyline points="22 4 12 14.01 9 11.08"/>
              </svg>
              <div className="stat-info">
                <span className="stat-value">{selectedAssessment.passing_score}%</span>
                <span className="stat-label">Passing Score</span>
              </div>
            </div>
          )}
        </div>

        {canStart && attemptHistory.some((h) => h.assessment_id === selectedAssessment.id && h.status === 'in_progress') ? (
          <div className="alert alert-warning">
            <p>You already have an active attempt for this assessment.</p>
            <button
              className="btn btn-primary"
              onClick={() => {
                const activeAttempt = attemptHistory.find(
                  (h) => h.assessment_id === selectedAssessment.id && h.status === 'in_progress'
                );
                if (activeAttempt) {
                  viewAttemptDetail(activeAttempt.id);
                }
              }}
            >
              Continue Attempt
            </button>
          </div>
        ) : canStart ? (
          <button
            className="btn btn-primary btn-lg"
            onClick={() => startAttempt(selectedAssessment.id)}
            disabled={testLoading}
          >
            {testLoading ? 'Starting...' : 'Start Test'}
          </button>
        ) : (
          <div className="alert alert-info">
            <p>This assessment is currently not available for attempts.</p>
          </div>
        )}
      </div>
    );
  };

  // Coding submission state
  const [codingSubmissions, setCodingSubmissions] = useState<Record<string, { code: string; language: string; submissionId: string | null; status: string; testResults: Array<{ test_case_index: number; passed: boolean; input_data: string; actual_output: string; error_message: string | null }> }>>({});
  const [codingLoading, setCodingLoading] = useState<Record<string, boolean>>({});
  const [supportedLanguages, setSupportedLanguages] = useState<Array<{ id: string }>>([]);

  // Fetch supported languages for coding questions
  useEffect(() => {
    const fetchLanguages = async () => {
      try {
        const response = await api.request<Array<{ id: string }>>('/coding/languages', {
          method: 'GET',
          headers: { 'Content-Type': 'application/json' },
        });
        setSupportedLanguages(response);
      } catch (err) {
        console.error('Failed to fetch supported languages:', err);
      }
    };
    fetchLanguages();
  }, []);

  // Submit code for coding question
  const submitCode = useCallback(async (questionId: string, code: string, language: string, attemptId: string) => {
    const questionKey = `${attemptId}-${questionId}`;
    setCodingLoading(prev => ({ ...prev, [questionKey]: true }));
    try {
      // Create submission
      const submitResponse = await api.request<{ id: string }>('/coding/submissions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question_id: questionId,
          source_code: code,
          language: language,
        }),
      });
      
      // Execute submission (runs against all test cases)
      await api.request('/coding/submissions/' + submitResponse.id + '/execute', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      });
      
      // Get results
      const result = await api.request<{
        id: string;
        question_id: string;
        status: string;
        test_results: Array<{ test_case_index: number; passed: boolean; input_data: string; actual_output: string; error_message: string | null; execution_time_ms?: number; memory_used_mb?: number }>;
        passed_count: number;
        total_count: number;
        score: number | null;
        points_earned?: number;
        error_message: string | null;
        completed_at?: string;
      }>('/coding/submissions/' + submitResponse.id, {
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
      });
      
      setCodingSubmissions(prev => ({
        ...prev,
        [questionKey]: {
          code,
          language,
          submissionId: submitResponse.id,
          status: result.status,
          testResults: result.test_results,
        },
      }));
      
      return result;
    } catch (err) {
      console.error('Code submission failed:', err);
      setCodingLoading(prev => ({ ...prev, [questionKey]: false }));
      throw err;
    } finally {
      setCodingLoading(prev => ({ ...prev, [questionKey]: false }));
    }
  }, []);

  // Handle MCQ answer selection
  const handleOptionSelect = useCallback((optionId: string, multiSelect: boolean, currentlySelected: string[]) => {
    if (multiSelect) {
      if (currentlySelected.includes(optionId)) {
        return currentlySelected.filter(id => id !== optionId);
      }
      return [...currentlySelected, optionId];
    }
    return [optionId];
  }, []);

  const renderTest = () => {
    if (!attempt || !currentQuestion) {
      return (
        <div className="testing-loading" role="status" aria-live="polite">
          <div className="loading-spinner" aria-hidden="true"></div>
          <p>Loading test...</p>
        </div>
      );
    }

    const totalQuestions = attemptHistory.filter((h) => h.assessment_id === attempt!.assessment_id).length;
    const questionNumber = currentQuestionIndex + 1;
    const question = currentQuestion.question;
    const questionKey = `${attempt.id}-${question.id}`;
    const codingSubmission = codingSubmissions[questionKey] || { code: '', language: '', submissionId: null, status: 'pending', testResults: [] };
    const isCodingLoading = codingLoading[questionKey] || false;

    return (
      <div className="test-interface">
        <header className="test-header">
          <div className="test-header-left">
            <button
              className="btn btn-ghost"
              onClick={() => setShowSubmitConfirm(true)}
              aria-label="Submit test"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
                <polyline points="22 4 12 14.01 9 11.08"/>
              </svg>
              Submit
            </button>
          </div>
          <div className="test-header-center">
            <span className="test-title">{attempt.assessment_title}</span>
            <span className="question-counter">
              Question {questionNumber} of {totalQuestions || '—'}
            </span>
          </div>
          <div className="test-header-right">
            {timeRemaining !== null && (
              <div className={`timer ${timeRemaining < 60 ? 'timer-warning' : ''}`}>
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <circle cx="12" cy="12" r="10"/>
                  <polyline points="12 6 12 12 16 14"/>
                </svg>
                <span className="timer-value">{formatTime(timeRemaining)}</span>
              </div>
            )}
          </div>
        </header>

        {testError && (
          <div className="alert alert-error" role="alert">
            <p>{testError}</p>
          </div>
        )}

        <div className="test-content">
          <div className="question-card">
            <div className="question-header">
              <span className="question-points">{currentQuestion.points} point{currentQuestion.points !== 1 ? 's' : ''}</span>
              {currentQuestion.is_skippable && (
                <span className="badge badge-info">Skippable</span>
              )}
            </div>
            <h2 className="question-title">{question.title}</h2>
            <div className="question-stem">
              <div className="question-stem-content" dangerouslySetInnerHTML={{ __html: question.stem }} />
              {question.explanation && (
                <div className="question-explanation" dangerouslySetInnerHTML={{ __html: question.explanation }} />
              )}
              {question.question_type === 'mcq_single' && (
                <div className="options-list" role="radiogroup" aria-label="Answer options">
                  {question.options && question.options.length > 0 ? (
                    question.options.map((option) => (
                      <label key={option.id} className="option-label">
                        <input
                          type="radio"
                          name="mcq-option"
                          value={option.id}
                          className="option-radio"
                          checked={answers[question.id]?.selected_option_ids?.[0] === option.id}
                          onChange={() => {
                                                  setAnswers(prev => ({
                              ...prev,
                              [question.id]: { selected_option_ids: [option.id] },
                            }));
                          }}
                        />
                        <span className="option-text" dangerouslySetInnerHTML={{ __html: option.text }} />
                      </label>
                    ))
                  ) : (
                    <div className="options-placeholder">
                      <p>No options available</p>
                    </div>
                  )}
                </div>
              )}
              {question.question_type === 'mcq_multi' && (
                <div className="options-list" role="group" aria-label="Answer options">
                  {question.options && question.options.length > 0 ? (
                    question.options.map((option) => {
                      const selectedIds: string[] = (answers[question.id]?.selected_option_ids as string[]) || [];
                      const isSelected = selectedIds.includes(option.id);
                      return (
                        <label key={option.id} className="option-label">
                          <input
                            type="checkbox"
                            value={option.id}
                            className="option-checkbox"
                            checked={isSelected}
                            onChange={() => {
                              const newSelected = handleOptionSelect(option.id, true, selectedIds);
                              setAnswers(prev => ({
                                ...prev,
                                [question.id]: { selected_option_ids: newSelected },
                              }));
                            }}
                          />
                          <span className="option-text" dangerouslySetInnerHTML={{ __html: option.text }} />
                        </label>
                      );
                    })
                  ) : (
                    <div className="options-placeholder">
                      <p>No options available</p>
                    </div>
                  )}
                </div>
              )}
              {question.question_type === 'coding' && (
                <div className="coding-question">
                  <div className="coding-header">
                    <div className="coding-languages">
                      <label htmlFor="coding-language" className="coding-language-label">Language:</label>
                      <select
                        id="coding-language"
                        className="coding-language-select"
                        value={codingSubmission.language}
                        onChange={(e) => {
                          const newCode = codingSubmissions[questionKey]?.code ?? '';
                          setCodingSubmissions(prev => ({
                            ...prev,
                            [questionKey]: { code: newCode, language: e.target.value, submissionId: null, status: 'pending', testResults: [] },
                          }));
                        }}
                        disabled={!!codingSubmission.submissionId}
                      >
                        {supportedLanguages.map((lang) => (
                          <option key={lang.id} value={lang.id}>
                            {lang.id.charAt(0).toUpperCase() + lang.id.slice(1)}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="coding-actions">
                      {codingSubmission.submissionId && (
                        <span className={`coding-status ${codingSubmission.status === 'completed' ? 'coding-success' : 'coding-error'}`}>
                          {codingSubmission.status === 'completed' ? `Passed ${codingSubmission.testResults.filter(t => t.passed).length}/${codingSubmission.testResults.length} test cases` : codingSubmission.status}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="coding-editor-wrapper">
                    <textarea
                      className="coding-textarea"
                      placeholder="Write your code here..."
                      value={codingSubmission.code}
                      onChange={(e) => {
                        setCodingSubmissions(prev => ({
                          ...prev,
                          [questionKey]: { code: e.target.value, language: codingSubmission.language, submissionId: null, status: 'pending', testResults: [] },
                        }));
                      }}
                      rows={12}
                      spellCheck={false}
                    />
                    <div className="coding-editor-footer">
                      <span className="coding-hint">Select a language from the dropdown above, then click "Run Tests" to execute.</span>
                    </div>
                  </div>
                  {question.test_cases && question.test_cases.length > 0 && (
                    <div className="coding-sample-tests">
                      <h4>Sample Test Cases</h4>
                      <div className="sample-tests-list">
                        {question.test_cases.map((tc) => (
                          <div key={tc.id} className="sample-test">
                            <div className="sample-test-input">
                              <span className="sample-test-label">Input:</span>
                              <pre className="sample-test-data">{tc.input_data}</pre>
                            </div>
                            {tc.description && (
                              <span className="sample-test-description">{tc.description}</span>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                  {codingSubmission.testResults && codingSubmission.testResults.length > 0 && (
                    <div className="coding-results">
                      <h4>Test Results</h4>
                      <div className="test-results-list">
                        {codingSubmission.testResults.map((result) => (
                          <div key={result.test_case_index} className={`test-result ${result.passed ? 'passed' : 'failed'}`}>
                            <span className="test-result-status">
                              {result.passed ? '✓ Passed' : '✗ Failed'}
                            </span>
                            {!result.passed && result.error_message && (
                              <span className="test-result-error">{result.error_message}</span>
                            )}
                            {result.actual_output && (
                              <pre className="test-result-output">{result.actual_output}</pre>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                  <div className="coding-submit-actions">
                    <button
                      className="btn btn-primary"
                      onClick={async () => {
                        if (!codingSubmission.code || !codingSubmission.language) {
                          setTestError('Please enter code and select a language');
                          return;
                        }
                        try {
                          setTestError(null);
                          await submitCode(question.id, codingSubmission.code, codingSubmission.language, attempt.id);
                        } catch (err) {
                          setTestError(err instanceof Error ? err.message : 'Code submission failed');
                        }
                      }}
                      disabled={!codingSubmission.code || !codingSubmission.language || isCodingLoading}
                    >
                      {isCodingLoading ? 'Running...' : codingSubmission.submissionId ? 'Re-run Tests' : 'Run Tests'}
                    </button>
                  </div>
                </div>
              )}
              {question.question_type === 'subjective' && (
                <div className="subjective-question">
                  <textarea
                    className="textarea"
                    placeholder="Enter your answer..."
                    rows={8}
                    value={answers[question.id]?.text || ''}
                    onChange={(e) => {
                      setAnswers(prev => ({
                        ...prev,
                        [question.id]: { ...prev[question.id], text: e.target.value },
                      }));
                    }}
                  ></textarea>
                </div>
              )}
              {question.question_type === 'text' && (
                <div className="text-question">
                  <textarea
                    className="textarea"
                    placeholder="Enter your response..."
                    rows={6}
                    value={answers[question.id]?.text || ''}
                    onChange={(e) => {
                      setAnswers(prev => ({
                        ...prev,
                        [question.id]: { ...prev[question.id], text: e.target.value },
                      }));
                    }}
                  ></textarea>
                </div>
              )}
            </div>
          </div>

          <div className="question-navigation">
            <div className="nav-buttons">
              <button
                className="btn btn-secondary"
                onClick={() => {
                  if (currentQuestionIndex > 0) {
                    fetchQuestion(currentQuestionIndex - 1);
                  }
                }}
                disabled={currentQuestionIndex === 0}
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="15 18 9 12 15 6"/>
                </svg>
                Previous
              </button>
              <button
                className="btn btn-secondary"
                onClick={() => {
                  fetchQuestion(currentQuestionIndex + 1);
                }}
              >
                Next
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="9 18 15 12 9 6"/>
                </svg>
              </button>
            </div>
            {currentQuestion.is_skippable && (
              <button
                className="btn btn-ghost"
                onClick={() => {
                  fetchQuestion(currentQuestionIndex + 1);
                }}
              >
                Skip Question
              </button>
            )}
          </div>
        </div>
      </div>
    );
  };

  const renderResults = () => {
    if (!attemptDetail) {
      return (
        <div className="testing-loading" role="status" aria-live="polite">
          <div className="loading-spinner" aria-hidden="true"></div>
          <p>Loading results...</p>
        </div>
      );
    }

    const scorePercentage = attemptDetail.percentage !== null ? attemptDetail.percentage : attemptDetail.score;
    const passed = attemptDetail.passed;
    const isPassed = passed === true;

    return (
      <div className="results-interface">
        <div className={`results-header ${isPassed ? 'results-passed' : 'results-failed'}`}>
          <div className="results-icon">
            {isPassed ? (
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
                <polyline points="22 4 12 14.01 9 11.08"/>
              </svg>
            ) : (
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="12" r="10"/>
                <line x1="15" y1="9" x2="9" y2="15"/>
                <line x1="9" y1="9" x2="15" y2="15"/>
              </svg>
            )}
          </div>
          <h1 className="results-title">
            {isPassed ? 'Congratulations!' : 'Keep Practicing!'}
          </h1>
          <p className="results-subtitle">
            {isPassed
              ? 'You passed this assessment. Great job!'
              : 'You did not meet the passing score. Keep practicing to improve your score.'}
          </p>
        </div>

        <div className="results-stats">
          <div className="stat-card stat-large">
            <span className="stat-value">{scorePercentage !== null ? `${scorePercentage.toFixed(1)}%` : '—'}</span>
            <span className="stat-label">Score</span>
          </div>
          <div className="stat-card stat-large">
            <span className="stat-value">
              {attemptDetail.correct_answers}/{attemptDetail.total_questions}
            </span>
            <span className="stat-label">Correct Answers</span>
          </div>
          <div className="stat-card">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <circle cx="12" cy="12" r="10"/>
              <polyline points="12 6 12 12 16 14"/>
            </svg>
            <div className="stat-info">
              <span className="stat-value">{formatDuration(attemptDetail.time_spent_seconds)}</span>
              <span className="stat-label">Time Spent</span>
            </div>
          </div>
        </div>

        <div className="results-breakdown">
          <h3>Answer Breakdown</h3>
          <div className="breakdown-grid">
            <div className="breakdown-item correct">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
                <polyline points="22 4 12 14.01 9 11.08"/>
              </svg>
              <div>
                <strong>{attemptDetail.correct_answers}</strong>
                <span>Correct</span>
              </div>
            </div>
            <div className="breakdown-item incorrect">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="12" r="10"/>
                <line x1="15" y1="9" x2="9" y2="15"/>
                <line x1="9" y1="9" x2="15" y2="15"/>
              </svg>
              <div>
                <strong>{attemptDetail.incorrect_answers}</strong>
                <span>Incorrect</span>
              </div>
            </div>
            <div className="breakdown-item skipped">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>
              </svg>
              <div>
                <strong>{attemptDetail.unanswered_questions}</strong>
                <span>Unanswered</span>
              </div>
            </div>
          </div>
        </div>

        {attemptDetail.question_results && attemptDetail.question_results.length > 0 && (
          <div className="question-review">
            <h3>Question Review</h3>
            <div className="review-list">
              {attemptDetail.question_results.map((q, index) => (
                <div key={q.question_id} className={`review-item ${q.is_correct ? 'correct' : 'incorrect'}`}>
                  <div className="review-number">Q{index + 1}</div>
                  <div className="review-content">
                    <span className="review-title">{q.question_title || 'Question'}</span>
                    <span className={`review-status ${q.is_correct ? 'correct' : 'incorrect'}`}>
                      {q.is_correct ? 'Correct' : 'Incorrect'}
                    </span>
                    {q.points_earned !== null && (
                      <span className="review-points">
                        {q.points_earned} / {q.points} points
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="results-actions">
          <button
            className="btn btn-primary"
            onClick={() => {
              setView('list');
              setAttempt(null);
              setAttemptDetail(null);
              fetchAssessments();
              fetchAttemptHistory();
            }}
          >
            Back to Assessments
          </button>
          <button
            className="btn btn-secondary"
            onClick={() => viewAttemptDetail(attemptDetail.id)}
          >
            View Detailed Results
          </button>
        </div>
      </div>
    );
  };

  const renderHistory = () => (
    <div className="attempt-history">
      <header className="history-header">
        <h1>My Attempt History</h1>
        <button
          className="btn btn-secondary"
          onClick={() => setView('list')}
        >
          Back to Assessments
        </button>
      </header>

      {historyLoading ? (
        <div className="testing-loading" role="status" aria-live="polite">
          <div className="loading-spinner" aria-hidden="true"></div>
          <p>Loading attempt history...</p>
        </div>
      ) : attemptHistory.length === 0 ? (
        <div className="testing-empty">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M12 2v7"/>
            <path d="M12 16v3"/>
            <path d="M4.93 12.93l1.41 1.41"/>
            <path d="M17.66 12.93l1.41 1.41"/>
            <path d="M12 2l-1.41 1.41"/>
            <path d="M12 2l1.41 1.41"/>
          </svg>
          <h3>No attempts yet</h3>
          <p>Start your first mock test to see your attempt history here.</p>
          <button
            className="btn btn-primary"
            onClick={() => setView('list')}
          >
            View Assessments
          </button>
        </div>
      ) : (
        <div className="history-list">
          {attemptHistory.map((item) => (
            <article key={item.id} className="history-item">
              <div className="history-info">
                <span className="history-title">{item.assessment_title}</span>
                <span className="badge badge-sm badge-${item.status === 'submitted' ? 'success' : item.status === 'in_progress' ? 'warning' : 'info'}">
                  {getStatusLabel(item.status)}
                </span>
              </div>
              <div className="history-stats">
                {item.score !== null && (
                  <span className={`history-score ${item.passed ? 'passed' : 'failed'}`}>
                    {item.score.toFixed(1)}%
                  </span>
                )}
                {item.percentage !== null && item.score === null && (
                  <span className="history-score">{item.percentage.toFixed(1)}%</span>
                )}
                <span className="history-meta">
                  {item.total_questions} questions · {formatDuration(item.time_spent_seconds)}
                </span>
              </div>
              <div className="history-actions">
                <button
                  className="btn btn-ghost btn-sm"
                  onClick={() => viewAttemptDetail(item.id)}
                >
                  View Details
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );

  const renderAttemptDetail = () => {
    if (detailLoading) {
      return (
        <div className="testing-loading" role="status" aria-live="polite">
          <div className="loading-spinner" aria-hidden="true"></div>
          <p>Loading...</p>
        </div>
      );
    }

    if (!attemptDetail) return null;

    return (
      <div className="attempt-detail">
        <button
          className="btn btn-ghost"
          onClick={() => setView('history')}
          aria-label="Back to history"
        >
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <line x1="19" y1="12" x2="5" y2="12"/>
            <polyline points="12 19 5 12 12 5"/>
          </svg>
          Back to History
        </button>

        <h1 className="detail-title">{attemptDetail.assessment_title}</h1>

        <div className="detail-stats">
          <div className="stat-card stat-large">
            <span className="stat-value">{attemptDetail.percentage !== null ? `${attemptDetail.percentage.toFixed(1)}%` : '—'}</span>
            <span className="stat-label">Score</span>
          </div>
          <div className="stat-card">
            <span className="stat-value">{attemptDetail.total_questions}</span>
            <span className="stat-label">Total Questions</span>
          </div>
          <div className="stat-card">
            <span className="stat-value">{attemptDetail.answered_questions}</span>
            <span className="stat-label">Answered</span>
          </div>
          <div className="stat-card">
            <span className="stat-value">{attemptDetail.unanswered_questions}</span>
            <span className="stat-label">Unanswered</span>
          </div>
        </div>

        <div className="detail-breakdown">
          <div className="breakdown-summary">
            <div className="breakdown-stat correct">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
                <polyline points="22 4 12 14.01 9 11.08"/>
              </svg>
              <div className="breakdown-value">{attemptDetail.correct_answers}</div>
              <div className="breakdown-label">Correct</div>
            </div>
            <div className="breakdown-stat incorrect">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="12" r="10"/>
                <line x1="15" y1="9" x2="9" y2="15"/>
                <line x1="9" y1="9" x2="15" y2="15"/>
              </svg>
              <div className="breakdown-value">{attemptDetail.incorrect_answers}</div>
              <div className="breakdown-label">Incorrect</div>
            </div>
          </div>
        </div>

        {attemptDetail.question_results && attemptDetail.question_results.length > 0 && (
          <div className="detail-questions">
            <h3>Question Details</h3>
            <div className="questions-list">
              {attemptDetail.question_results.map((q, index) => (
                <div key={q.question_id} className={`question-result ${q.is_correct ? 'correct' : 'incorrect'}`}>
                  <div className="question-result-header">
                    <span className="q-number">Q{index + 1}</span>
                    <span className="q-title">{q.question_title || 'Question'}</span>
                    <span className={`q-status ${q.is_correct ? 'correct' : 'incorrect'}`}>
                      {q.is_correct ? 'Correct' : 'Incorrect'}
                    </span>
                  </div>
                  <div className="question-result-meta">
                    <span>Points: {q.points}</span>
                    {q.points_earned !== null && (
                      <span>Earned: {q.points_earned}</span>
                    )}
                  </div>
                  {q.answer_data && (
                    <details className="answer-details">
                      <summary>View Answer</summary>
                      <pre className="answer-data">
                        {JSON.stringify(q.answer_data, null, 2)}
                      </pre>
                    </details>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="detail-actions">
          <button
            className="btn btn-primary"
            onClick={() => setView('history')}
          >
            Back to History
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="testing-page">
      <header className="page-header">
        <div className="page-header-content">
          <h1>Mock Tests</h1>
          <p>Practice with full-length mock tests to prepare for placement exams.</p>
        </div>
        <nav className="page-tabs" aria-label="Testing sections">
          <button
            className={`tab ${view === 'list' ? 'active' : ''}`}
            onClick={() => {
              setView('list');
              setSelectedAssessment(null);
            }}
          >
            Assessments
          </button>
          <button
            className={`tab ${view === 'history' ? 'active' : ''}`}
            onClick={() => setView('history')}
          >
            My Attempts
          </button>
        </nav>
      </header>

      <main className="page-content">
        {view === 'list' && renderList()}
        {view === 'details' && renderDetails()}
        {view === 'test' && renderTest()}
        {view === 'results' && renderResults()}
        {view === 'history' && renderHistory()}
        {view === 'attempt-detail' && renderAttemptDetail()}
      </main>

      {showSubmitConfirm && (
        <div className="modal-overlay" onClick={() => setShowSubmitConfirm(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true" aria-labelledby="modal-title">
            <h2 id="modal-title" className="modal-title">Submit Assessment?</h2>
            <p className="modal-body">
              Are you sure you want to submit your answers? This action cannot be undone.
              {Object.keys(answers).length > 0 && (
                <span className="modal-highlight">
                  You have answered {Object.keys(answers).length} question(s).
                </span>
              )}
            </p>
            <div className="modal-actions">
              <button
                className="btn btn-secondary"
                onClick={() => setShowSubmitConfirm(false)}
              >
                Cancel
              </button>
              <button
                className="btn btn-primary"
                onClick={() => {
                  setShowSubmitConfirm(false);
                  submitAttempt('submit');
                }}
              >
                Submit Answers
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}