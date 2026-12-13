import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import './Navbar.css';

export function Navbar() {
  const { user, isAuthenticated, logout, isLoading } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/');
  };

  if (isLoading) {
    return (
      <nav className="navbar" role="navigation" aria-label="Main navigation">
        <div className="navbar-container">
          <Link to="/" className="navbar-brand" aria-label="SkillSprint Home">
            <svg className="navbar-logo" viewBox="0 0 32 32" fill="none" aria-hidden="true">
              <rect width="32" height="32" rx="8" fill="currentColor"/>
              <path d="M16 8L16 24M8 16L24 16" stroke="white" strokeWidth="2.5" strokeLinecap="round"/>
            </svg>
            <span className="navbar-title">SkillSprint</span>
          </Link>
        </div>
      </nav>
    );
  }

  return (
    <nav className="navbar" role="navigation" aria-label="Main navigation">
      <div className="navbar-container">
        <Link to="/" className="navbar-brand" aria-label="SkillSprint Home">
          <svg className="navbar-logo" viewBox="0 0 32 32" fill="none" aria-hidden="true">
            <rect width="32" height="32" rx="8" fill="currentColor"/>
            <path d="M16 8L16 24M8 16L24 16" stroke="white" strokeWidth="2.5" strokeLinecap="round"/>
          </svg>
          <span className="navbar-title">SkillSprint</span>
        </Link>
        <div className="navbar-actions">
          {isAuthenticated && user ? (
            <>
              <Link to={user.role === 'student' ? '/dashboard' : user.role === 'teacher' ? '/teacher/dashboard' : '/admin/dashboard'} className="btn btn-ghost">
                Dashboard
              </Link>
              <div className="user-menu">
                <span className="user-name">{user.full_name}</span>
                <span className="user-role-badge">{user.role}</span>
                <button onClick={handleLogout} className="btn btn-ghost btn-sm" disabled={isLoading}>
                  Logout
                </button>
              </div>
            </>
          ) : (
            <>
              <Link to="/login" className="btn btn-ghost">Sign In</Link>
              <Link to="/register" className="btn btn-primary">Get Started</Link>
            </>
          )}
        </div>
      </div>
    </nav>
  );
}