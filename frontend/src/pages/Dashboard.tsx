import { Navbar } from '../components/Navbar';
import { Footer } from '../components/Footer';
import './DashboardPage.css';

export function Dashboard() {
  return (
    <div className="dashboard-page">
      <Navbar />
      <main className="dashboard-main">
        <div className="dashboard-container">
          <header className="dashboard-header">
            <h1>Dashboard</h1>
            <p>Your placement preparation overview</p>
          </header>
          <div className="dashboard-content">
            <div className="dashboard-placeholder">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <rect x="3" y="3" width="18" height="18" rx="2"/>
                <path d="M9 12h6M9 16h6"/>
              </svg>
              <h2>Dashboard Coming Soon</h2>
              <p>
                Your personalized dashboard will show your assessment scores, learning progress,
                practice streaks, and AI-powered recommendations.
              </p>
            </div>
          </div>
        </div>
      </main>
      <Footer />
    </div>
  );
}