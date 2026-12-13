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

export function AIQuizPage() {
  const props: PlaceholderPageProps = {
    title: 'AI Quiz',
    description: 'Experience personalized AI-powered quizzes that adapt to your learning style and target your weak areas.',
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <circle cx="12" cy="12" r="10"/>
        <path d="M12 6v6l4 2"/>
        <path d="M9 14l3 3 6-6"/>
      </svg>
    ),
    features: [
      'Dynamic quiz generation based on your performance history',
      'Adaptive difficulty that adjusts question-by-question',
      'Instant AI explanations for every answer',
      'Natural language Q&A for concept clarification',
      'Simulated interview scenarios with AI evaluator',
      'Personalized question banks targeting knowledge gaps',
      'Real-time hints and guided problem-solving',
      'Progress tracking with AI learning insights'
    ]
  };

  return <PlaceholderPage {...props} />;
}