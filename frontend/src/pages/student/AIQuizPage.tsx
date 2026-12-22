import { useState, useEffect, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, generateQuizQuestions } from '../../services/api';
import './AIQuizPage.css';

// Types for quiz data
export interface QuizOption {
  id: string;
  text: string;
}

export interface QuizQuestion {
  id: string;
  type: 'mcq_single' | 'mcq_multiple' | 'short_answer' | 'text';
  title: string;
  stem: string;
  difficulty: string;
  points: number;
  options: QuizOption[];
  correct_option_ids: string[];
  short_answer_text: string;
  explanation: string;
}

export interface QuizAttempt {
  questions: QuizQuestion[];
  answers: Record<string, string | string[] | null>;
  currentIndex: number;
  startedAt: string | null;
  submittedAt: string | null;
  status: 'setup' | 'in_progress' | 'review' | 'results';
  score: number | null;
  passed: boolean | null;
  results: QuizResult[] | null;
  error: string | null;
}

export interface QuizResult {
  questionId: string;
  questionTitle: string;
  questionType: string;
  userAnswer: string | string[] | null;
  correctAnswer: string | string[];
  isCorrect: boolean;
  explanation: string;
  points: number;
  pointsEarned: number;
}

const DIFFICULTIES = ['easy', 'medium', 'hard'];
const QUESTION_COUNTS = [3, 5, 8, 10, 15, 20];

function parseQuizContent(content: string): QuizQuestion[] {
  try {
    const parsed = JSON.parse(content);
    if (Array.isArray(parsed)) {
      return parsed as QuizQuestion[];
    }
    return [];
  } catch {
    return [];
  }
}

function formatStudentName(fullName: string | undefined): string {
  if (!fullName) return 'Student';
  return fullName.split(' ')[0] || fullName;
}

function QuizSetup({ onStart }: { onStart: (data: {
  topic: string | null;
  difficulty: string | null;
  questionCount: number;
}) => void }) {
  const [topic, setTopic] = useState('');
  const [difficulty, setDifficulty] = useState<string | null>(null);
  const [questionCount, setQuestionCount] = useState(5);
  const navigate = useNavigate();

  const handleStart = () => {
    onStart({
      topic: topic.trim() || null,
      difficulty: difficulty || null,
      questionCount,
    });
  };

  return (
    <div className="ai-quiz-setup">
      <div className="setup-header">
        <h1>AI Quiz Setup</h1>
        <p>Generate a personalized quiz powered by AI. Select your preferences below.</p>
      </div>

      <div className="setup-form">
        <div className="form-group">
          <label className="form-label">
            <span className="label-text">Topic (optional)</span>
            <span className="label-hint">Leave empty for mixed topics</span>
          </label>
          <input
            type="text"
            className="form-input"
            placeholder="e.g., Number Systems, Profit and Loss"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label">
            <span className="label-text">Difficulty</span>
            <span className="label-hint">Optional filter</span>
          </label>
          <div className="difficulty-options">
            {DIFFICULTIES.map((d) => (
              <button
                key={d}
                type="button"
                className={`difficulty-chip ${difficulty === d ? 'selected' : ''}`}
                onClick={() => setDifficulty(difficulty === d ? null : d)}
              >
                {d.charAt(0).toUpperCase() + d.slice(1)}
              </button>
            ))}
          </div>
        </div>

        <div className="form-group">
          <label className="form-label">
            <span className="label-text">Number of questions</span>
            <span className="label-hint">{questionCount} questions</span>
          </label>
          <div className="count-options">
            {QUESTION_COUNTS.map((c) => (
              <button
                key={c}
                type="button"
                className={`count-chip ${questionCount === c ? 'selected' : ''}`}
                onClick={() => setQuestionCount(c)}
              >
                {c}
              </button>
            ))}
          </div>
        </div>

        <div className="setup-actions">
          <button type="button" className="btn btn-secondary" onClick={() => navigate('/dashboard')}>
            Cancel
          </button>
          <button type="button" className="btn btn-primary" onClick={handleStart}>
            Start AI Quiz
          </button>
        </div>
      </div>
    </div>
  );
}

function QuizReview({
  questions,
  answers,
  onSubmit,
  onBack,
}: {
  questions: QuizQuestion[];
  answers: Record<string, string | string[] | null>;
  onSubmit: () => void;
  onBack: () => void;
}) {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const allAnswered = questions.every((q) => answers[q.id] !== null && answers[q.id] !== '');

  return (
    <div className="ai-quiz-review">
      <div className="review-header">
        <h1>Review Your Answers</h1>
        <p>You have {questions.length} questions. Review before submitting.</p>
      </div>

      <div className="review-summary">
        <div className="summary-stat">
          <span className="stat-value">{questions.length}</span>
          <span className="stat-label">Total</span>
        </div>
        <div className="summary-stat">
          <span className={`stat-value ${allAnswered ? 'correct' : ''}`}>
            {questions.filter((q) => answers[q.id] !== null && answers[q.id] !== '').length}
          </span>
          <span className="stat-label">Answered</span>
        </div>
        <div className="summary-stat">
          <span className="stat-value">
            {questions.filter((q) => answers[q.id] === null || answers[q.id] === '').length}
          </span>
          <span className="stat-label">Unanswered</span>
        </div>
      </div>

      <div className="review-list">
        {questions.map((q, idx) => {
          const answer = answers[q.id];
          const isAnswered = answer !== null && answer !== '';
          const isExpanded = expandedId === q.id;

          return (
            <div
              key={q.id}
              className={`review-item ${isExpanded ? 'expanded' : ''} ${!isAnswered ? 'unanswered' : ''}`}
            >
              <div className="review-item-header" onClick={() => setExpandedId(isExpanded ? null : q.id)}>
                <div className="review-item-number">Q{idx + 1}</div>
                <div className="review-item-title">{q.title || q.stem.slice(0, 60)}</div>
                <div className={`review-item-status ${isAnswered ? 'answered' : 'unanswered'}`}>
                  {isAnswered ? 'Answered' : 'Unanswered'}
                </div>
              </div>
              {isExpanded && (
                <div className="review-item-body">
                  <p className="review-question-stem">{q.stem}</p>
                  {q.type.startsWith('mcq') && q.options.length > 0 && (
                    <div className="review-options">
                      {q.options.map((opt) => {
                        const selected = Array.isArray(answer)
                          ? answer.includes(opt.id)
                          : answer === opt.id;
                        return (
                          <div
                            key={opt.id}
                            className={`review-option ${selected ? 'selected' : ''}`}
                          >
                            <span className="option-marker">{selected ? '✓' : '○'}</span>
                            <span className="option-text">{opt.text}</span>
                          </div>
                        );
                      })}
                    </div>
                  )}
                  {q.type === 'short_answer' && (
                    <p className="review-answer-text">{answer || '—'}</p>
                  )}
                  {q.type === 'text' && (
                    <p className="review-answer-text">{answer || '—'}</p>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="review-actions">
        <button type="button" className="btn btn-secondary" onClick={onBack}>
          Back
        </button>
        <button
          type="button"
          className="btn btn-primary"
          disabled={!allAnswered}
          onClick={onSubmit}
        >
          Submit Quiz
        </button>
      </div>
    </div>
  );
}

function QuizResultDisplay({
  results,
  questions,
  score,
  passed,
  onRestart,
  onDashboard,
}: {
  results: QuizResult[];
  questions: QuizQuestion[];
  score: number | null;
  passed: boolean | null;
  onRestart: () => void;
  onDashboard: () => void;
}) {
  const correctCount = results.filter((r) => r.isCorrect).length;
  const totalCount = results.length;

  return (
    <div className="ai-quiz-results">
      <div className="results-header">
        <div className={`results-score-badge ${passed ? 'passed' : 'failed'}`}>
          <span className="score-value">{score !== null ? Math.round(score) : '—'}</span>
          <span className="score-label">{passed ? 'Passed' : 'Not Passed'}</span>
        </div>
        <p className="results-subtitle">
          You answered {correctCount} of {totalCount} questions correctly
        </p>
      </div>

      <div className="results-stats">
        <div className="stat-row">
          <span className="stat-label">Correct</span>
          <span className="stat-value correct">{correctCount}</span>
        </div>
        <div className="stat-row">
          <span className="stat-label">Incorrect</span>
          <span className="stat-value incorrect">{totalCount - correctCount}</span>
        </div>
        <div className="stat-row">
          <span className="stat-label">Score</span>
          <span className="stat-value">{score !== null ? `${Math.round(score)}%` : '—'}</span>
        </div>
        <div className="stat-row">
          <span className="stat-label">Passed</span>
          <span className={`stat-value ${passed ? 'yes' : 'no'}`}>
            {passed ? 'Yes' : 'No'}
          </span>
        </div>
      </div>

      <div className="results-list">
        {results.map((result, idx) => {
          const question = questions.find((q) => q.id === result.questionId);
          return (
            <div key={result.questionId} className={`result-item ${result.isCorrect ? 'correct' : 'incorrect'}`}>
              <div className="result-header">
                <div className="result-number">Q{idx + 1}</div>
                <div className="result-title">{result.questionTitle || question?.title || 'Question'}</div>
                <div className={`result-badge ${result.isCorrect ? 'correct' : 'incorrect'}`}>
                  {result.isCorrect ? 'Correct' : 'Incorrect'}
                </div>
              </div>
              <div className="result-body">
                <div className="result-question">
                  <p className="result-stem">{question?.stem}</p>
                </div>
                <div className="result-answer-section">
                  <div className="answer-block">
                    <span className="answer-label">Your answer</span>
                    <p className="answer-value">{result.userAnswer ?? '—'}</p>
                  </div>
                  <div className="answer-block correct-block">
                    <span className="answer-label">Correct answer</span>
                    <p className="answer-value">{result.correctAnswer}</p>
                  </div>
                </div>
                {question && (
                  <div className="result-explanation">
                    <span className="explanation-label">Explanation</span>
                    <p className="explanation-text">{question.explanation || result.explanation}</p>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      <div className="results-actions">
        <button type="button" className="btn btn-secondary" onClick={onDashboard}>
          Back to Dashboard
        </button>
        <button type="button" className="btn btn-primary" onClick={onRestart}>
          Try Another Quiz
        </button>
      </div>
    </div>
  );
}

function QuizInProgress({
  questions,
  answers,
  currentIndex,
  onChangeAnswer,
  onNext,
  onPrev,
  onReview,
}: {
  questions: QuizQuestion[];
  answers: Record<string, string | string[] | null>;
  currentIndex: number;
  onChangeAnswer: (questionId: string, answer: string | string[] | null) => void;
  onNext: () => void;
  onPrev: () => void;
  onReview: () => void;
}) {
  const current = questions[currentIndex];
  const isAnswered = answers[current.id] !== null && answers[current.id] !== '';
  const selectedOptionIds = Array.isArray(answers[current.id])
    ? answers[current.id] as string[]
    : answers[current.id]
    ? [answers[current.id] as string]
    : [];

  const handleOptionSelect = (optionId: string) => {
    if (current.type === 'mcq_multiple') {
      const newSelected = selectedOptionIds.includes(optionId)
        ? selectedOptionIds.filter((id) => id !== optionId)
        : [...selectedOptionIds, optionId];
      onChangeAnswer(current.id, newSelected);
    } else {
      onChangeAnswer(current.id, optionId);
    }
  };

  const handleClearAnswer = () => {
    onChangeAnswer(current.id, null);
  };

  return (
    <div className="ai-quiz-progress">
      <div className="progress-header">
        <div className="progress-nav">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={currentIndex === 0}
            onClick={onPrev}
          >
            ← Previous
          </button>
          <div className="question-indicator">
            Question {currentIndex + 1} of {questions.length}
          </div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={currentIndex === questions.length - 1}
            onClick={onNext}
          >
            Next →
          </button>
        </div>
      </div>

      <div className="progress-progress-bar">
        <div
          className="progress-bar-fill"
          style={{ width: `${((currentIndex + 1) / questions.length) * 100}%` }}
        />
      </div>

      <div className="progress-question-card">
        <div className="question-meta">
          <span className={`difficulty-badge difficulty-${current.difficulty}`}>
            {current.difficulty}
          </span>
          <span className="points-badge">{current.points} pts</span>
        </div>

        <h2 className="question-title">{current.title || `Question ${currentIndex + 1}`}</h2>
        <p className="question-stem">{current.stem}</p>

        {current.type.startsWith('mcq') && current.options.length > 0 && (
          <div className="question-options">
            {current.options.map((opt) => {
              const isSelected = selectedOptionIds.includes(opt.id);
              return (
                <button
                  key={opt.id}
                  type="button"
                  className={`option-btn ${isSelected ? 'selected' : ''}`}
                  onClick={() => handleOptionSelect(opt.id)}
                >
                  <span className="option-marker">
                    {isSelected ? '●' : '○'}
                  </span>
                  <span className="option-text">{opt.text}</span>
                </button>
              );
            })}
          </div>
        )}

        {current.type === 'short_answer' && (
          <div className="short-answer-area">
            <textarea
              className="short-answer-input"
              placeholder="Type your answer here..."
              value={(answers[current.id] as string) || ''}
              onChange={(e) => onChangeAnswer(current.id, e.target.value)}
              rows={4}
            />
          </div>
        )}

        {current.type === 'text' && (
          <div className="text-answer-area">
            <textarea
              className="text-answer-input"
              placeholder="Type your answer here..."
              value={(answers[current.id] as string) || ''}
              onChange={(e) => onChangeAnswer(current.id, e.target.value)}
              rows={4}
            />
          </div>
        )}

        <div className="question-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleClearAnswer}
            disabled={!isAnswered}
          >
            Clear Answer
          </button>
          {current.type.startsWith('mcq') && (
            <span className="answer-hint">
              {current.type === 'mcq_multiple'
                ? 'Select all that apply. Click again to deselect.'
                : 'Select one option.'}
            </span>
          )}
        </div>
      </div>

      <div className="progress-footer">
        <button
          type="button"
          className="btn btn-primary"
          onClick={onReview}
          disabled={!isAnswered}
        >
          Review Answers
        </button>
        <div className="progress-info">
          <span className="answered-count">
            {questions.filter((q) => answers[q.id] !== null && answers[q.id] !== '').length} answered
          </span>
          <span className="total-count">/ {questions.length}</span>
        </div>
      </div>
    </div>
  );
}

export function AIQuizPage() {
  const navigate = useNavigate();
  const [attempt, setAttempt] = useState<QuizAttempt>({
    questions: [],
    answers: {},
    currentIndex: 0,
    startedAt: null,
    submittedAt: null,
    status: 'setup',
    score: null,
    passed: null,
    results: null,
    error: null,
  });

  const [categories, setCategories] = useState<Array<{
    category_id: string;
    category_name: string;
    accuracy: number | null;
    questions_answered: number;
  }>>([]);
  const [, setSubmitting] = useState(false);
  const studentNameRef = useRef<string>('Student');

  // Fetch category performance for context
  useEffect(() => {
    if (attempt.status === 'setup') {
      const loadContext = async () => {
        try {
          const user = await api.getCurrentUser();
          studentNameRef.current = formatStudentName(user.full_name);

          const response = await api.request<{ items: Array<{
            category_id: string;
            category_name: string;
            category_path: string | null;
            questions_attempted: number;
            questions_answered: number;
            questions_correct: number;
            questions_incorrect: number;
            accuracy: number | null;
          }> }>('/gamification/progress/categories', { method: 'GET' });

          setCategories(response.items.map((item: {
            category_id: string;
            category_name: string;
            category_path: string | null;
            questions_attempted: number;
            questions_answered: number;
            questions_correct: number;
            questions_incorrect: number;
            accuracy: number | null;
          }) => ({
            category_id: item.category_id,
            category_name: item.category_name,
            accuracy: item.accuracy,
            questions_answered: item.questions_answered,
          })));
        } catch {
          // Context load failure is non-blocking
        }
      };
      loadContext();
    }
  }, [attempt.status]);

  const startQuiz = useCallback(async (params: {
    topic: string | null;
    difficulty: string | null;
    questionCount: number;
  }) => {
    setAttempt((prev) => ({ ...prev, status: 'in_progress', error: null }));

    try {
      const result = await generateQuizQuestions({
        topic: params.topic,
        difficulty: params.difficulty,
        question_count: params.questionCount,
        category_strengths: categories.length > 0
          ? categories.map((c: { category_id: string; category_name: string; accuracy: number | null; questions_answered: number }) => ({
              category_id: c.category_id,
              category_name: c.category_name,
              accuracy_percent: c.accuracy,
              questions_answered: c.questions_answered,
            }))
          : null,
        student_name: studentNameRef.current,
      });

      if (!result.available) {
        setAttempt((prev) => ({
          ...prev,
          status: 'setup',
          error: result.error || 'AI quiz generation failed',
        }));
        return;
      }

      if (!result.content) {
        setAttempt((prev) => ({
          ...prev,
          status: 'setup',
          error: 'No quiz content received',
        }));
        return;
      }

      const questions = parseQuizContent(result.content);
      if (questions.length === 0) {
        setAttempt((prev) => ({
          ...prev,
          status: 'setup',
          error: 'Generated quiz was empty',
        }));
        return;
      }

      const answers: Record<string, string | string[] | null> = {};
      questions.forEach((q) => {
        answers[q.id] = null;
      });

      setAttempt({
        questions,
        answers,
        currentIndex: 0,
        startedAt: new Date().toISOString(),
        submittedAt: null,
        status: 'in_progress',
        score: null,
        passed: null,
        results: null,
        error: null,
      });
    } catch (err) {
      setAttempt((prev) => ({
        ...prev,
        status: 'setup',
        error: err instanceof Error ? err.message : 'Failed to generate quiz',
      }));
    } finally {
      // loading state handled by attempting
    }
  }, [categories]);

  const changeAnswer = useCallback((questionId: string, answer: string | string[] | null) => {
    setAttempt((prev) => ({
      ...prev,
      answers: { ...prev.answers, [questionId]: answer },
    }));
  }, []);

  const nextQuestion = useCallback(() => {
    setAttempt((prev) => ({
      ...prev,
      currentIndex: Math.min(prev.currentIndex + 1, prev.questions.length - 1),
    }));
  }, []);

  const prevQuestion = useCallback(() => {
    setAttempt((prev) => ({
      ...prev,
      currentIndex: Math.max(prev.currentIndex - 1, 0),
    }));
  }, []);

  const goToReview = useCallback(() => {
    setAttempt((prev) => ({ ...prev, status: 'review' }));
  }, []);

  const goBackToQuiz = useCallback(() => {
    setAttempt((prev) => ({ ...prev, status: 'in_progress' }));
  }, []);

  const submitQuiz = useCallback(async () => {
    setSubmitting(true);
    try {
      const { questions, answers } = attempt;
      const results: QuizResult[] = questions.map((q) => {
        const userAnswer = answers[q.id];
        let correctAnswer: string | string[];
        let isCorrect = false;
        let pointsEarned = 0;

        if (q.type === 'mcq_single') {
          correctAnswer = q.correct_option_ids[0] || '';
          const selected = (userAnswer as string) || '';
          isCorrect = selected === correctAnswer;
          pointsEarned = isCorrect ? q.points : 0;
        } else if (q.type === 'mcq_multiple') {
          correctAnswer = q.correct_option_ids;
          const selected = (userAnswer as string[]) || [];
          const selectedSet = new Set(selected);
          const correctSet = new Set(correctAnswer);
          isCorrect = selectedSet.size === correctSet.size &&
            [...selectedSet].every((id) => correctSet.has(id));
          pointsEarned = isCorrect ? q.points : 0;
        } else if (q.type === 'short_answer') {
          correctAnswer = q.short_answer_text || '';
          const userText = (userAnswer as string)?.trim().toLowerCase() || '';
          const correctText = (correctAnswer as string)?.trim().toLowerCase() || '';
          isCorrect = userText === correctText;
          pointsEarned = isCorrect ? q.points : 0;
        } else {
          correctAnswer = '';
          isCorrect = false;
          pointsEarned = 0;
        }

        return {
          questionId: q.id,
          questionTitle: q.title,
          questionType: q.type,
          userAnswer,
          correctAnswer,
          isCorrect,
          explanation: q.explanation,
          points: q.points,
          pointsEarned,
        };
      });

      const totalPoints = results.reduce((sum, r) => sum + r.points, 0);
      const earnedPoints = results.reduce((sum, r) => sum + r.pointsEarned, 0);
      const score = totalPoints > 0 ? (earnedPoints / totalPoints) * 100 : 0;
      const passed = score >= 60;

      setAttempt({
        ...attempt,
        status: 'results',
        submittedAt: new Date().toISOString(),
        score,
        passed,
        results,
      });
    } finally {
      setSubmitting(false);
    }
  }, [attempt]);

  const restartQuiz = useCallback(() => {
    setAttempt({
      questions: [],
      answers: {},
      currentIndex: 0,
      startedAt: null,
      submittedAt: null,
      status: 'setup',
      score: null,
      passed: null,
      results: null,
      error: null,
    });
  }, []);

  const goToDashboard = useCallback(() => {
    navigate('/dashboard');
  }, [navigate]);

  // Render helpers
  if (attempt.status === 'setup') {
    return (
      <div className="ai-quiz-page">
        <QuizSetup onStart={startQuiz} />
        {attempt.error && (
          <div className="setup-error">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="error-icon">
              <circle cx="12" cy="12" r="10" />
              <path d="M12 8v4M12 16h.01" />
            </svg>
            <p>{attempt.error}</p>
            <button type="button" className="btn btn-secondary btn-sm" onClick={restartQuiz}>
              Try Again
            </button>
          </div>
        )}
      </div>
    );
  }

  if (attempt.status === 'in_progress') {
    return (
      <div className="ai-quiz-page">
        <QuizInProgress
          questions={attempt.questions}
          answers={attempt.answers}
          currentIndex={attempt.currentIndex}
          onChangeAnswer={changeAnswer}
          onNext={nextQuestion}
          onPrev={prevQuestion}
          onReview={goToReview}
        />
      </div>
    );
  }

  if (attempt.status === 'review') {
    return (
      <div className="ai-quiz-page">
        <QuizReview
          questions={attempt.questions}
          answers={attempt.answers}
          onSubmit={submitQuiz}
          onBack={goBackToQuiz}
        />
      </div>
    );
  }

  if (attempt.status === 'results') {
    return (
      <div className="ai-quiz-page">
        <QuizResultDisplay
          results={attempt.results || []}
          questions={attempt.questions}
          score={attempt.score}
          passed={attempt.passed}
          onRestart={restartQuiz}
          onDashboard={goToDashboard}
        />
      </div>
    );
  }

  return (
    <div className="ai-quiz-page">
      <div className="loading-state">
        <div className="loading-spinner" />
        <p>Loading quiz...</p>
      </div>
    </div>
  );
}
