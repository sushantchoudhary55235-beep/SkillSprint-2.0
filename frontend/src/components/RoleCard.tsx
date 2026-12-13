import './RoleCard.css';

interface RoleCardProps {
  icon: React.ReactNode;
  title: string;
  description: string;
  features: string[];
  ctaText: string;
  ctaHref: string;
}

export function RoleCard({ icon, title, description, features, ctaText, ctaHref }: RoleCardProps) {
  return (
    <article className="role-card">
      <div className="role-icon" aria-hidden="true">
        {icon}
      </div>
      <h3 className="role-title">{title}</h3>
      <p className="role-description">{description}</p>
      <ul className="role-features" aria-label={`${title} features`}>
        {features.map((feature, index) => (
          <li key={index}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <polyline points="20 6 9 17 4 12"/>
            </svg>
            {feature}
          </li>
        ))}
      </ul>
      <a href={ctaHref} className="btn btn-outline role-cta">
        {ctaText}
      </a>
    </article>
  );
}