import { FeatureCard } from './FeatureCard';
import './Features.css';

const features = [
  {
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M9 11l3 3L22 4"/>
        <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
      </svg>
    ),
    title: 'Smart Assessments',
    description: 'AI-driven adaptive tests that adjust difficulty in real-time to accurately measure your aptitude, coding, and technical skills.'
  },
  {
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="12" cy="12" r="10"/>
        <path d="M12 6v6l4 2"/>
      </svg>
    ),
    title: 'Personalized Learning',
    description: 'Custom study paths generated from your assessment results, targeting weak areas with spaced repetition and curated resources.'
  },
  {
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M18 20V10"/>
        <path d="M12 20V4"/>
        <path d="M6 20v-6"/>
      </svg>
    ),
    title: 'Performance Analytics',
    description: 'Real-time dashboards tracking progress, predicting placement readiness, and highlighting improvement trends with actionable insights.'
  },
  {
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>
      </svg>
    ),
    title: 'Gamified Learning',
    description: 'Streaks, XP, badges, leaderboards, and daily challenges that keep you motivated and engaged throughout your preparation journey.'
  },
  {
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 17a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z"/>
        <path d="M12 3v4M12 14v2M17 14h2M7 14H5M15.5 5.5l1.4 1.4M18.4 18.4l1.4 1.4M5.5 18.4l1.4-1.4M5.5 5.5l1.4-1.4"/>
      </svg>
    ),
    title: 'AI Learning Assistant',
    description: 'Context-aware AI tutor providing explanations, hints, interview simulations, and personalized recommendations powered by Gemini.'
  }
];

export function Features() {
  return (
    <section id="features" className="features" aria-labelledby="features-title">
      <div className="features-container">
        <header className="section-header">
          <h2 id="features-title" className="section-title">Everything You Need to Succeed</h2>
          <p className="section-description">
            Comprehensive tools designed to transform your placement preparation from overwhelming to achievable.
          </p>
        </header>
        <div className="features-grid">
          {features.map((feature, index) => (
            <FeatureCard key={index} {...feature} />
          ))}
        </div>
      </div>
    </section>
  );
}