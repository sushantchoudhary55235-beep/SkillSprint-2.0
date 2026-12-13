import { RoleCard } from './RoleCard';
import './RoleCards.css';

const roles = [
  {
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
        <circle cx="12" cy="7" r="4"/>
      </svg>
    ),
    title: 'Student',
    description: 'Prepare for placements with personalized learning paths, adaptive assessments, and gamified practice sessions.',
    features: [
      'Adaptive diagnostic assessments',
      'Personalized study plans',
      'Coding playground with AI hints',
      'Progress tracking & analytics',
      'Streaks, badges & leaderboards',
      'AI interview simulations'
    ],
    ctaText: 'Start Preparing',
    ctaHref: '/register'
  },
  {
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>
        <circle cx="9" cy="7" r="4"/>
        <path d="M23 21v-2a4 4 0 0 0-3-3.87"/>
        <path d="M16 3.13a4 4 0 0 1 0 7.75"/>
      </svg>
    ),
    title: 'Teacher',
    description: 'Monitor student progress, create custom assessments, and generate placement readiness reports for your cohort.',
    features: [
      'Cohort progress dashboards',
      'Custom assessment builder',
      'Individual student insights',
      'Placement readiness reports',
      'Automated grading & feedback',
      'Bulk student management'
    ],
    ctaText: 'Request Access',
    ctaHref: '/contact'
  },
  {
    icon: (
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <rect x="2" y="3" width="20" height="14" rx="2"/>
        <path d="M8 21h8"/>
        <path d="M12 17v4"/>
      </svg>
    ),
    title: 'Admin',
    description: 'Configure platform settings, manage users, moderate content, and monitor system health across the organization.',
    features: [
      'User & role management',
      'Content moderation tools',
      'System analytics & monitoring',
      'Global configuration',
      'Audit logs & compliance',
      'Integration management'
    ],
    ctaText: 'Admin Portal',
    ctaHref: '/admin'
  }
];

export function RoleCards() {
  return (
    <section className="roles" aria-labelledby="roles-title">
      <div className="roles-container">
        <header className="section-header">
          <h2 id="roles-title" className="section-title">Built for Every Role</h2>
          <p className="section-description">
            Whether you're preparing for placements, guiding students, or managing the platform,
            SkillSprint adapts to your needs.
          </p>
        </header>
        <div className="roles-grid">
          {roles.map((role, index) => (
            <RoleCard key={index} {...role} />
          ))}
        </div>
      </div>
    </section>
  );
}