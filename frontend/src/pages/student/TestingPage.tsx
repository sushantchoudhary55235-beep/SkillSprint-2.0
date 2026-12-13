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

export function TestingPage() {
  const props: PlaceholderPageProps = {
    title: 'Testing',
    description: 'Take adaptive assessments, practice tests, and coding challenges to measure and improve your skills.',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M9 11l3 3L22 4"/>
        <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
      </svg>
    ),
    features: [
      'Adaptive diagnostic assessments that adjust difficulty in real-time',
      'Full-length mock tests simulating actual placement exams',
      'Coding challenges with integrated IDE and instant feedback',
      'Timed practice sessions with performance analytics',
      'Question-level explanations and solution walkthroughs',
      'Company-specific test patterns and previous year papers',
      'AI-generated practice tests targeting weak areas',
      'Real-time leaderboards and percentile rankings'
    ]
  };

  return <PlaceholderPage {...props} />;
}