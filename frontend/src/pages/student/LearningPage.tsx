import './PlaceholderPage.css';

interface PlaceholderPageProps {
  title: string;
  description: string;
  icon: React.ReactNode;
  features: string[];
}

function PlaceholderPage({ title, description, icon, features }: PlaceholderPageProps) {
  return (
    <div className="placeholder-page">
      <header className="placeholder-header">
        <div className="placeholder-icon" aria-hidden="true">
          {icon}
        </div>
        <div className="placeholder-content">
          <h1>{title}</h1>
          <p>{description}</p>
        </div>
      </header>
      <section className="placeholder-features" aria-labelledby="features-title">
        <h2 id="features-title" className="visually-hidden">Planned Features</h2>
        <ul className="features-list" role="list">
          {features.map((feature, index) => (
            <li key={index}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <polyline points="20 6 9 17 4 12"/>
              </svg>
              {feature}
            </li>
          ))}
        </ul>
      </section>
      <div className="placeholder-status">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="10"/>
          <path d="M12 6v6l4 2"/>
        </svg>
        <p>This section is under development. Check back soon!</p>
      </div>
    </div>
  );
}

export function LearningPage() {
  const props: PlaceholderPageProps = {
    title: 'Learning',
    description: 'Access your personalized learning paths, practice materials, and track your progress across all subjects.',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/>
        <path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>
      </svg>
    ),
    features: [
      'Adaptive learning paths based on your assessment results',
      'Curated study materials for Aptitude, Coding, and Technical subjects',
      'Spaced repetition system for long-term retention',
      'Video lessons and interactive explanations',
      'Progress tracking with detailed analytics',
      'AI-powered content recommendations'
    ]
  };

  return <PlaceholderPage {...props} />;
}