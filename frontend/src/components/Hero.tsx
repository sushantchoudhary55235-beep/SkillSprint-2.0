import { Link } from 'react-router-dom';
import './Hero.css';

export function Hero() {
  return (
    <section className="hero" aria-labelledby="hero-title">
      <div className="hero-container">
        <div className="hero-content">
          <h1 id="hero-title" className="hero-title">
            Know your readiness before your recruiter does.
          </h1>
          <p className="hero-description">
            SkillSprint helps you assess, practice, and improve your placement readiness
            with AI-powered adaptive learning, gamified practice, and real-time analytics.
          </p>
          <div className="hero-actions">
            <Link to="/register" className="btn btn-primary btn-lg">
              Get Started
            </Link>
            <Link to="#features" className="btn btn-secondary btn-lg">
              Explore Features
            </Link>
          </div>
          <p className="hero-trust">
            Join thousands of students preparing for their dream placements
          </p>
        </div>
        <div className="hero-visual" aria-hidden="true">
          <div className="hero-illustration">
            <div className="illustration-card">
              <div className="illustration-header">
                <div className="illustration-dots">
                  <span></span><span></span><span></span>
                </div>
              </div>
              <div className="illustration-content">
                <div className="chart-bar" style={{ '--height': '60%' } as React.CSSProperties}></div>
                <div className="chart-bar" style={{ '--height': '80%' } as React.CSSProperties}></div>
                <div className="chart-bar" style={{ '--height': '45%' } as React.CSSProperties}></div>
                <div className="chart-bar" style={{ '--height': '90%' } as React.CSSProperties}></div>
                <div className="chart-bar" style={{ '--height': '70%' } as React.CSSProperties}></div>
              </div>
              <div className="illustration-footer">
                <span className="badge badge-success">Readiness: 87%</span>
              </div>
            </div>
            <div className="floating-badge badge-primary">
              <span>+24%</span> Improvement
            </div>
            <div className="floating-badge badge-accent">
              <span>5.2h</span> Weekly Practice
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}