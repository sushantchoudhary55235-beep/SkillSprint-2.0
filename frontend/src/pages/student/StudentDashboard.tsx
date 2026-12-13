import './StudentDashboard.css';

export function StudentDashboard() {
  return (
    <div className="student-dashboard">
      <section className="welcome-section" aria-labelledby="welcome-title">
        <div className="welcome-content">
          <h1 id="welcome-title" className="welcome-title">
            Welcome back, <span className="highlight">Alex</span>!
          </h1>
          <p className="welcome-subtitle">
            Here's your placement preparation overview. Keep up the great work!
          </p>
        </div>
        <div className="welcome-stats">
          <div className="stat-card">
            <span className="stat-value">87%</span>
            <span className="stat-label">Readiness Score</span>
            <div className="stat-trend positive">+5% this week</div>
          </div>
          <div className="stat-card">
            <span className="stat-value">12</span>
            <span className="stat-label">Days Streak</span>
            <div className="stat-trend positive">Longest: 21 days</div>
          </div>
          <div className="stat-card">
            <span className="stat-value">2,450</span>
            <span className="stat-label">Total XP</span>
            <div className="stat-trend positive">+350 this week</div>
          </div>
        </div>
      </section>

      <section className="progress-section" aria-labelledby="progress-title">
        <header className="section-header">
          <h2 id="progress-title" className="section-title">Learning Progress</h2>
          <a href="/dashboard/learning" className="section-link">View all</a>
        </header>
        <div className="progress-grid">
          <article className="progress-card">
            <div className="progress-header">
              <div className="progress-icon aptitude" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 20h9"/>
                  <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>
                </svg>
              </div>
              <div className="progress-info">
                <h3>Aptitude</h3>
                <span className="progress-percent">78%</span>
              </div>
            </div>
            <div className="progress-bar">
              <div className="progress-fill" style={{ width: '78%' }}></div>
            </div>
            <div className="progress-meta">
              <span>5 of 12 topics mastered</span>
              <span className="next-session">Next: Quantitative Reasoning</span>
            </div>
          </article>

          <article className="progress-card">
            <div className="progress-header">
              <div className="progress-icon coding" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <polyline points="16 18 22 12 16 6"/>
                  <polyline points="8 6 2 12 8 18"/>
                </svg>
              </div>
              <div className="progress-info">
                <h3>Coding</h3>
                <span className="progress-percent">62%</span>
              </div>
            </div>
            <div className="progress-bar">
              <div className="progress-fill" style={{ width: '62%' }}></div>
            </div>
            <div className="progress-meta">
              <span>8 of 20 problems solved</span>
              <span className="next-session">Next: Arrays & Strings</span>
            </div>
          </article>

          <article className="progress-card">
            <div className="progress-header">
              <div className="progress-icon technical" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="2" y="3" width="20" height="14" rx="2"/>
                  <path d="M8 21h8"/>
                  <path d="M12 17v4"/>
                </svg>
              </div>
              <div className="progress-info">
                <h3>Technical</h3>
                <span className="progress-percent">45%</span>
              </div>
            </div>
            <div className="progress-bar">
              <div className="progress-fill" style={{ width: '45%' }}></div>
            </div>
            <div className="progress-meta">
              <span>3 of 8 modules completed</span>
              <span className="next-session">Next: System Design Basics</span>
            </div>
          </article>
        </div>
      </section>

      <div className="two-column-grid">
        <section className="assessment-section" aria-labelledby="assessment-title">
          <header className="section-header">
            <h2 id="assessment-title" className="section-title">Recent Assessments</h2>
            <a href="/dashboard/testing" className="section-link">View all</a>
          </header>
          <div className="assessment-list">
            <article className="assessment-item">
              <div className="assessment-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M9 11l3 3L22 4"/>
                  <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
                </svg>
              </div>
              <div className="assessment-info">
                <h3>Quantitative Aptitude - Diagnostic</h3>
                <p>Completed 2 hours ago · 82% score</p>
              </div>
              <span className="badge badge-success">Passed</span>
            </article>
            <article className="assessment-item">
              <div className="assessment-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="16 18 22 12 16 6"/>
                  <polyline points="8 6 2 12 8 18"/>
                </svg>
              </div>
              <div className="assessment-info">
                <h3>Coding Challenge - Arrays</h3>
                <p>Completed yesterday · 65% score</p>
              </div>
              <span className="badge badge-warning">Needs Review</span>
            </article>
            <article className="assessment-item">
              <div className="assessment-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <rect x="2" y="3" width="20" height="14" rx="2"/>
                  <path d="M8 21h8"/>
                  <path d="M12 17v4"/>
                </svg>
              </div>
              <div className="assessment-info">
                <h3>Technical - Database Concepts</h3>
                <p>Scheduled for tomorrow · Not started</p>
              </div>
              <span className="badge badge-info">Upcoming</span>
            </article>
          </div>
        </section>

        <section className="activity-section" aria-labelledby="activity-title">
          <header className="section-header">
            <h2 id="activity-title" className="section-title">Recent Activity</h2>
            <a href="/dashboard/reports" className="section-link">View all</a>
          </header>
          <div className="activity-list">
            <article className="activity-item">
              <div className="activity-icon completed" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <polyline points="20 6 9 17 4 12"/>
                </svg>
              </div>
              <div className="activity-info">
                <p><strong>Completed</strong> "Time & Work" practice session</p>
                <span className="activity-time">2 hours ago</span>
              </div>
              <span className="activity-xp">+50 XP</span>
            </article>
            <article className="activity-item">
              <div className="activity-icon streak" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>
                </svg>
              </div>
              <div className="activity-info">
                <p><strong>Streak extended</strong> to 12 days</p>
                <span className="activity-time">Yesterday</span>
              </div>
              <span className="activity-xp">+100 XP</span>
            </article>
            <article className="activity-item">
              <div className="activity-icon badge-earned" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>
                </svg>
              </div>
              <div className="activity-info">
                <p><strong>Earned badge</strong> "Quick Learner"</p>
                <span className="activity-time">3 days ago</span>
              </div>
              <span className="activity-xp">+200 XP</span>
            </article>
            <article className="activity-item">
              <div className="activity-icon assessment" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                  <polyline points="14 2 14 8 20 8"/>
                </svg>
              </div>
              <div className="activity-info">
                <p><strong>Started</strong> "Verbal Reasoning" assessment</p>
                <span className="activity-time">5 days ago</span>
              </div>
              <span className="activity-xp">In progress</span>
            </article>
          </div>
        </section>
      </div>

      <section className="streak-xp-section" aria-labelledby="streak-xp-title">
        <header className="section-header">
          <h2 id="streak-xp-title" className="section-title">Streak & XP</h2>
        </header>
        <div className="streak-xp-grid">
          <article className="streak-card">
            <div className="streak-header">
              <div className="streak-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M17 18a5 5 0 0 0-10 0"/>
                  <path d="M12 2v7"/>
                  <path d="M12 16v3"/>
                  <path d="M4.93 12.93l1.41 1.41"/>
                  <path d="M17.66 12.93l1.41 1.41"/>
                  <path d="M6.34 17.66l1.41-1.41"/>
                  <path d="M16.23 7.34l1.41-1.41"/>
                </svg>
              </div>
              <div>
                <p className="streak-label">Current Streak</p>
                <p className="streak-value">12 days</p>
              </div>
            </div>
            <div className="streak-visual">
              <div className="streak-days">
                {[...Array(14)].map((_, i) => (
                  <div
                    key={i}
                    className={`streak-day ${i < 12 ? 'active' : ''} ${i === 11 ? 'today' : ''}`}
                    title={i === 11 ? 'Today' : `Day ${i + 1}`}
                  >
                    {i === 11 && <span className="flame">🔥</span>}
                  </div>
                ))}
              </div>
              <p className="streak-caption">Keep it up! 3 more days for a 2-week streak.</p>
            </div>
          </article>

          <article className="xp-card">
            <div className="xp-header">
              <div className="xp-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>
                </svg>
              </div>
              <div>
                <p className="xp-label">Total XP</p>
                <p className="xp-value">2,450</p>
              </div>
            </div>
            <div className="xp-level">
              <div className="xp-level-info">
                <span>Level 3</span>
                <span>2,450 / 3,000 XP</span>
              </div>
              <div className="xp-bar">
                <div className="xp-fill" style={{ width: '81.67%' }}></div>
              </div>
              <p className="xp-caption">550 XP to reach Level 4</p>
            </div>
            <div className="xp-breakdown">
              <div className="xp-source">
                <span>Assessments</span>
                <span>1,200 XP</span>
              </div>
              <div className="xp-source">
                <span>Practice</span>
                <span>800 XP</span>
              </div>
              <div className="xp-source">
                <span>Streaks</span>
                <span>300 XP</span>
              </div>
              <div className="xp-source">
                <span>Badges</span>
                <span>150 XP</span>
              </div>
            </div>
          </article>
        </div>
      </section>
    </div>
  );
}