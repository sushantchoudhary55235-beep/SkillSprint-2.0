import { useEffect, useState, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { api, fetchCodingQuestion, ExecutionResult, SubmissionRecord, SupportedLanguageInfo, CodingQuestionDetail } from '../../services/api';
import './CodeProblem.css';

const TERMINAL_STATUSES = new Set([
  'completed',
  'runtime_error',
  'compilation_error',
  'time_limit_exceeded',
  'memory_limit_exceeded',
  'cancelled',
]);

const POLL_INTERVAL_MS = 800;

export function CodeProblem() {
  const { questionId } = useParams<{ questionId: string }>();
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();

  const [question, setQuestion] = useState<CodingQuestionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [languages, setLanguages] = useState<SupportedLanguageInfo[]>([]);
  const [selectedLanguage, setSelectedLanguage] = useState<string>('');
  const [sourceCode, setSourceCode] = useState('');
  const [lastSubmissionId, setLastSubmissionId] = useState<string | null>(null);
  const [executing, setExecuting] = useState(false);
  const [executionResult, setExecutionResult] = useState<ExecutionResult | null>(null);
  const [submissions, setSubmissions] = useState<SubmissionRecord[]>([]);
  const [submissionLoading, setSubmissionLoading] = useState(false);

  const pollingTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const mountedRef = useRef(false);

  // Load question + languages when auth or questionId changes
  useEffect(() => {
    if (!isAuthenticated || !questionId) return;
    const controller = new AbortController();

    const load = async () => {
      try {
        setLoading(true);
        setError(null);
        const [data, langs] = await Promise.all([
          fetchCodingQuestion(questionId, controller.signal),
          api.request<SupportedLanguageInfo[]>('/coding/languages', { method: 'GET', signal: controller.signal }),
        ]);
        setQuestion(data);
        setLanguages(langs);
        setSourceCode('');
        setLastSubmissionId(null);
        setExecutionResult(null);
        setSubmissions([]);
        setSelectedLanguage(langs.find((l: SupportedLanguageInfo) => l.id === 'python')?.id || langs[0]?.id || '');
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Failed to load coding problem');
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    };

    load();
    return () => controller.abort();
  }, [isAuthenticated, questionId]);

  // Single polling effect: starts when lastSubmissionId is set, stops on terminal status
  useEffect(() => {
    if (!lastSubmissionId) return;

    mountedRef.current = true;
    abortControllerRef.current = new AbortController();

    pollingTimerRef.current = setInterval(async () => {
      if (!lastSubmissionId || !mountedRef.current) return;

      try {
        const result = await api.getExecutionResult(lastSubmissionId, abortControllerRef.current?.signal);
        if (!mountedRef.current) return;

        setExecutionResult(result);

        if (TERMINAL_STATUSES.has(result.status)) {
          clearInterval(pollingTimerRef.current!);
          await loadSubmissions(abortControllerRef.current?.signal);
        }
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        if (!mountedRef.current) return;
        // Keep polling on transient errors; only stop on terminal status
      }
    }, POLL_INTERVAL_MS);

    return () => {
      mountedRef.current = false;
      if (pollingTimerRef.current) {
        clearInterval(pollingTimerRef.current);
        pollingTimerRef.current = null;
      }
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }
    };
  }, [lastSubmissionId]);

  // Cleanup polling on unmount
  useEffect(() => {
    return () => {
      mountedRef.current = false;
      if (pollingTimerRef.current) {
        clearInterval(pollingTimerRef.current);
      }
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
    };
  }, []);

  const loadSubmissions = async (signal?: AbortSignal) => {
    if (!question?.id) return;
    try {
      setSubmissionLoading(true);
      const list = await api.getSubmissionHistory(question.id, signal);
      if (list) setSubmissions(list);
    } catch (err) {
      if (signal?.aborted) return;
      /* silent */
    } finally {
      if (!signal?.aborted) setSubmissionLoading(false);
    }
  };

  const handleSubmit = async () => {
    if (!question || !selectedLanguage || !sourceCode.trim()) return;
    setExecuting(true);
    setError(null);
    try {
      const created = await api.createCodeSubmission(question.id, selectedLanguage, sourceCode);
      setLastSubmissionId(created.id);
      setExecutionResult(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create submission');
    } finally {
      setExecuting(false);
    }
  };

  const handleExecute = async () => {
    if (!lastSubmissionId) return;
    setExecuting(true);
    setError(null);
    try {
      await api.executeCodeSubmission(lastSubmissionId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to execute');
    } finally {
      setExecuting(false);
    }
  };

  if (loading) {
    return (
      <div className="code-problem">
        <div className="loading-state" role="status" aria-live="polite">
          <div className="loading-spinner" aria-hidden="true"></div>
          <p>Loading problem...</p>
        </div>
      </div>
    );
  }

  if (error && !question) {
    return (
      <div className="code-problem">
        <div className="error-state">
          <p>{error}</p>
        </div>
      </div>
    );
  }

  if (!question) {
    return (
      <div className="code-problem">
        <div className="error-state">
          <p>Problem not found.</p>
          <button className="btn btn-secondary" onClick={() => navigate('/coding')}>
            Back to Problems
          </button>
        </div>
      </div>
    );
  }

  const sampleCases = question.sample_test_cases || [];

  return (
    <div className="code-problem">
      <header className="problem-header">
        <div className="header-left">
          <button className="back-btn" onClick={() => navigate('/coding')}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M19 12H5" />
              <polyline points="12 19 5 12 12 5" />
            </svg>
            Back to Problems
          </button>
          <div className="problem-badges">
            {question.difficulty && (
              <span className={`difficulty-badge difficulty-${question.difficulty.toLowerCase()}`}>
                {question.difficulty}
              </span>
            )}
          </div>
        </div>
        {question.points != null && (
          <span className="points-badge">{question.points} pts</span>
        )}
      </header>

      <div className="problem-layout">
        <aside className="problem-statement">
          <section className="statement-section">
            <h2 className="statement-title">{question.title}</h2>
            <div className="problem-meta-line">
              {question.category_name && (
                <span className="topic-tag">{question.category_name}</span>
              )}
              {question.estimated_time_seconds != null && (
                <span className="time-tag">~{Math.ceil(question.estimated_time_seconds / 60)} min</span>
              )}
            </div>
          </section>

          <section className="statement-section">
            <h3 className="section-label">Problem Statement</h3>
            <div className="statement-body">
              {question.stem}
            </div>
          </section>

          {question.assets && question.assets.length > 0 && (
            <section className="statement-section">
              <h3 className="section-label">Sample Input/Output</h3>
              <div className="sample-block">
                {question.assets.map((asset: { id: string; name?: string; input_format?: string; output_format?: string }) => (
                  <div key={asset.id} className="asset-row">
                    <span className="asset-label">
                      {asset.name && (
                        <span className="asset-name">{asset.name}</span>
                      )}
                      {asset.input_format && (
                        <span className="asset-type">Input</span>
                      )}
                      {asset.output_format && (
                        <span className="asset-type">Output</span>
                      )}
                    </span>
                    <pre className="asset-code">{asset.input_format || asset.output_format}</pre>
                  </div>
                ))}
              </div>
            </section>
          )}

          {sampleCases.length > 0 && (
            <section className="statement-section">
              <h3 className="section-label">Sample Test Cases</h3>
              <div className="test-case-list">
                {sampleCases.map((tc: { id: string; description: string | null; input_data: string; test_case_type: string; sort_order: number }) => (
                  <div key={tc.id} className="test-case-item">
                    <div className="tc-header">
                      <span className="tc-type">Sample</span>
                      {tc.description && <span className="tc-desc">{tc.description}</span>}
                    </div>
                    <div className="tc-body">
                      {tc.input_data && (
                        <div className="tc-field">
                          <span className="tc-label">Input</span>
                          <pre className="tc-code">{tc.input_data}</pre>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}

          {question.explanation && (
            <section className="statement-section">
              <h3 className="section-label">Hint / Explanation</h3>
              <div className="statement-body">
                {question.explanation}
              </div>
            </section>
          )}

          <section className="statement-section">
            <h3 className="section-label">Constraints</h3>
            <div className="constraint-block">
              {question.constraints || (
                <span className="text-muted">No constraints specified.</span>
              )}
            </div>
          </section>
        </aside>

        <main className="code-editor-panel">
          <div className="editor-header">
            <div className="editor-controls">
              <label className="language-select-label">
                Language:
                <select
                  className="language-select"
                  value={selectedLanguage}
                  onChange={e => setSelectedLanguage(e.target.value)}
                  aria-label="Select programming language"
                >
                  {languages.map((l: SupportedLanguageInfo) => (
                    <option key={l.id} value={l.id}>
                      {l.id}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <div className="editor-actions">
              <button
                className="btn btn-secondary"
                onClick={() => setSourceCode('')}
              >
                Clear
              </button>
              <button
                className={`btn ${executing ? 'btn-secondary' : 'btn-primary'}`}
                onClick={lastSubmissionId ? handleExecute : handleSubmit}
                disabled={executing || !sourceCode.trim() || !selectedLanguage}
              >
                {executing ? 'Running...' : lastSubmissionId ? 'Run Tests' : 'Submit Code'}
              </button>
            </div>
          </div>

          <div className="editor-area">
            <div className="editor-wrapper">
              <textarea
                className="code-textarea"
                value={sourceCode}
                onChange={e => setSourceCode(e.target.value)}
                spellCheck={false}
                placeholder={`def solve(input):\n    # your code here\n    return result`}
                aria-label="Code editor"
              />
            </div>
          </div>

          <div className="output-panel">
            {executionResult ? (
              <div className={`output-content ${executionResult.status === 'completed' ? 'output-success' : executionResult.status === 'running' ? 'output-running' : 'output-error'}`}>
                {renderOutputStatus(executionResult)}
                {executionResult.status === 'completed' && (
                  <>
                    <div className="output-line output-status completed">
                      <span className="status-dot success"></span>
                      Execution completed ({executionResult.passed_count}/{executionResult.total_count} test cases passed)
                    </div>
                    {renderTestResults(executionResult.test_results)}
                    {executionResult.execution_time_ms != null && (
                      <div className="output-stats">
                        Execution time: {executionResult.execution_time_ms} ms
                      </div>
                    )}
                    {executionResult.score != null && (
                      <div className="output-score">
                        Score: {(executionResult.score * 100).toFixed(0)}%
                      </div>
                    )}
                  </>
                )}
                {executionResult.status === 'runtime_error' && (
                  <>
                    <div className="output-line output-status error">
                      <span className="status-dot fail"></span>
                      Runtime Error
                    </div>
                    {executionResult.error_message && (
                      <pre className="output-error-detail">{executionResult.error_message}</pre>
                    )}
                  </>
                )}
                {executionResult.status === 'compilation_error' && (
                  <>
                    <div className="output-line output-status error">
                      <span className="status-dot fail"></span>
                      Compilation Error
                    </div>
                    {executionResult.error_message && (
                      <pre className="output-error-detail">{executionResult.error_message}</pre>
                    )}
                  </>
                )}
                {executionResult.status === 'time_limit_exceeded' && (
                  <div className="output-line output-status error">
                    <span className="status-dot fail"></span>
                    Time Limit Exceeded
                  </div>
                )}
                {executionResult.status === 'memory_limit_exceeded' && (
                  <div className="output-line output-status error">
                    <span className="status-dot fail"></span>
                    Memory Limit Exceeded
                  </div>
                )}
              </div>
            ) : (
              <div className="output-placeholder">
                <p>Write your code and press "Submit Code" to run against sample test cases.</p>
              </div>
            )}
          </div>

          {executing && (
            <div className="loading-overlay">
              <div className="loading-spinner" aria-hidden="true"></div>
              <p>Running submission...</p>
            </div>
          )}

          <section className="submission-history-section">
            <h3 className="section-label history-title">Submission History</h3>
            {submissionLoading ? (
              <div className="history-loading">
                <div className="loading-spinner" aria-hidden="true"></div>
                <p>Loading submissions...</p>
              </div>
            ) : submissions.length === 0 ? (
              <p className="text-muted">No previous submissions for this problem.</p>
            ) : (
              <div className="history-list">
                {submissions.map((sub: SubmissionRecord) => (
                  <article key={sub.id} className="submission-item">
                    <div className="submission-meta">
                      <span className={`submission-status badge badge-${sub.status === 'completed' ? 'success' : sub.status === 'running' ? 'info' : sub.status === 'pending' ? 'warning' : 'danger'}`}>
                        {sub.status}
                      </span>
                      {sub.score != null && (
                        <span className="submission-score">Score: {(sub.score * 100).toFixed(0)}%</span>
                      )}
                      {sub.points_earned != null && sub.points_earned > 0 && (
                        <span className="submission-points">+{sub.points_earned} pts</span>
                      )}
                    </div>
                    <div className="submission-meta-bottom">
                      <span className="submission-language">{sub.language}</span>
                      <span className="submission-time">
                        {new Date(sub.created_at).toLocaleString()}
                      </span>
                    </div>
                    {sub.test_results && sub.test_results.length > 0 && (
                      <button
                        className="submission-details-btn"
                        onClick={() => {
                          // Build an ExecutionResult-like display object from the submission record
                          const displayResult: ExecutionResult = {
                            submission_id: sub.id,
                            status: sub.status,
                            test_results: sub.test_results || [],
                            passed_count: sub.test_results?.filter(t => t.passed).length || 0,
                            total_count: sub.test_results?.length || 0,
                            score: sub.score,
                            execution_time_ms: sub.execution_time_ms,
                            max_memory_mb: null,
                            error_message: null,
                            error_trace: null,
                            started_at: sub.started_at,
                            completed_at: sub.completed_at,
                          };
                          setExecutionResult(displayResult);
                          setLastSubmissionId(sub.id);
                        }}
                      >
                        View Details
                      </button>
                    )}
                  </article>
                ))}
              </div>
            )}
          </section>
        </main>
      </div>
    </div>
  );
}

function renderOutputStatus(result: ExecutionResult) {
  switch (result.status) {
    case 'running':
      return (
        <div className="output-line output-status">
          <span className="status-dot running"></span>
          Running tests...
        </div>
      );
    default:
      return null;
  }
}

function renderTestResults(testResults: ExecutionResult['test_results'] | undefined) {
  if (!testResults || testResults.length === 0) return null;
  return (
    <div className="test-results">
      {testResults.map((tc: { test_case_index: number; passed: boolean; input_data: string; expected_output: string; actual_output: string; execution_time_ms: number | null; memory_used_mb: number | null; status: string; error_message: string | null; error_trace: string | null }) => (
        <div key={tc.test_case_index} className={`test-result-item ${tc.passed ? 'passed' : 'failed'}`}>
          <div className="tc-result-header">
            <span className="tc-result-index">Test Case {tc.test_case_index + 1}</span>
            <span className={`tc-result-badge ${tc.passed ? 'badge-pass' : 'badge-fail'}`}>
              {tc.passed ? 'PASS' : 'FAIL'}
            </span>
          </div>
          {tc.input_data && (
            <div className="tc-result-input">
              <span><strong>Input:</strong></span>
              <pre>{tc.input_data}</pre>
            </div>
          )}
          {tc.expected_output && (
            <div className="tc-result-expected">
              <span><strong>Expected:</strong></span>
              <pre>{tc.expected_output}</pre>
            </div>
          )}
          {tc.actual_output && (
            <div className="tc-result-actual">
              <span><strong>Your Output:</strong></span>
              <pre>{tc.actual_output}</pre>
            </div>
          )}
          {tc.status !== 'completed' && tc.error_message && (
            <div className="tc-result-error">
              <span><strong>Error:</strong></span>
              <pre>{tc.error_message}</pre>
            </div>
          )}
          {tc.execution_time_ms != null && (
            <div className="tc-result-stats">
              {tc.execution_time_ms} ms
              {tc.memory_used_mb != null && ` · ${tc.memory_used_mb} MB`}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
