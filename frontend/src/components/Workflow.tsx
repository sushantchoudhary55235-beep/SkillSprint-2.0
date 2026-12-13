import './Workflow.css';

const workflowSteps = [
  {
    number: '01',
    label: 'ASSESS',
    description: 'Take adaptive diagnostic tests across aptitude, coding, and technical domains to establish your baseline.'
  },
  {
    number: '02',
    label: 'DIAGNOSE',
    description: 'AI analyzes your responses to identify specific knowledge gaps, misconceptions, and weak areas with precision.'
  },
  {
    number: '03',
    label: 'PRACTICE',
    description: 'Engage in personalized, gamified practice sessions targeting diagnosed weaknesses using spaced repetition.'
  },
  {
    number: '04',
    label: 'ANALYSE',
    description: 'Track real-time progress with detailed analytics, predictive readiness scores, and trend visualization.'
  },
  {
    number: '05',
    label: 'IMPROVE',
    description: 'Receive AI-generated recommendations, adjusted learning paths, and targeted next steps for continuous growth.'
  }
];

export function Workflow() {
  return (
    <section className="workflow" aria-labelledby="workflow-title">
      <div className="workflow-container">
        <header className="section-header">
          <h2 id="workflow-title" className="section-title">Your Path to Placement Ready</h2>
          <p className="section-description">
            A proven five-step framework that transforms assessment into achievement through intelligent iteration.
          </p>
        </header>
        <div className="workflow-track">
          {workflowSteps.map((step, index) => (
            <article key={step.label} className="workflow-step">
              <div className="step-marker" aria-hidden="true">
                <span className="step-number">{step.number}</span>
                {index < workflowSteps.length - 1 && <span className="step-connector" />}
              </div>
              <div className="step-content">
                <h3 className="step-label">{step.label}</h3>
                <p className="step-description">{step.description}</p>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}