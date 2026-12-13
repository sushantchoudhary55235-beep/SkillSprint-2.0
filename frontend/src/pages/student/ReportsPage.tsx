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

export function ReportsPage() {
  const props: PlaceholderPageProps = {
    title: 'Reports',
    description: 'View detailed performance analytics, progress trends, and placement readiness reports.',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <polyline points="14 2 14 8 20 8"/>
        <line x1="16" y1="13" x2="8" y2="13"/>
        <line x1="16" y1="17" x2="8" y2="17"/>
        <polyline points="10 9 9 9 8 9"/>
      </svg>
    ),
    features: [
      'Comprehensive performance dashboard with trend analysis',
      'Subject-wise breakdown: Aptitude, Coding, Technical',
      'Time-based progress tracking (daily, weekly, monthly)',
      'Placement readiness score with predictive modeling',
      'Comparative analytics against peer benchmarks',
      'Exportable PDF reports for interviews and reviews',
      'Weak area identification with improvement suggestions',
      'Assessment history with detailed question-level analysis'
    ]
  };

  return <PlaceholderPage {...props} />;
}