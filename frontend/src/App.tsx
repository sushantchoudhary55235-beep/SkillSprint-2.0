import { Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { Suspense, lazy } from 'react';
import { DashboardLayout } from './components/layout/DashboardLayout';
import { useAuth } from './context/AuthContext';
import './App.css';

const Loading = () => (
  <div className="loading-screen" role="status" aria-live="polite">
    <div className="loading-spinner" aria-hidden="true"></div>
    <p>Loading SkillSprint...</p>
  </div>
);

const LandingPage = lazy(() => import('./pages/LandingPage').then(module => ({ default: module.LandingPage })));
const Login = lazy(() => import('./pages/Login').then(module => ({ default: module.Login })));
const Register = lazy(() => import('./pages/Register').then(module => ({ default: module.Register })));

// Student Dashboard routes (lazy loaded)
const StudentDashboard = lazy(() => import('./pages/student/StudentDashboard').then(module => ({ default: module.StudentDashboard })));
const LearningPage = lazy(() => import('./pages/student/LearningPage').then(module => ({ default: module.LearningPage })));
const ReportsPage = lazy(() => import('./pages/student/ReportsPage').then(module => ({ default: module.ReportsPage })));
const TestingPage = lazy(() => import('./pages/student/TestingPage').then(module => ({ default: module.TestingPage })));
const AIQuizPage = lazy(() => import('./pages/student/AIQuizPage').then(module => ({ default: module.AIQuizPage })));
const StudentProfile = lazy(() => import('./pages/student/StudentProfile').then(module => ({ default: module.StudentProfile })));

// Placeholder pages for Teacher and Admin dashboards
const TeacherDashboardPlaceholder = () => (
  <div className="placeholder-page">
    <h1>Teacher Dashboard</h1>
    <p>Teacher dashboard is coming soon. Your account requires admin approval.</p>
  </div>
);

const AdminDashboardPlaceholder = () => (
  <div className="placeholder-page">
    <h1>Admin Dashboard</h1>
    <p>Admin dashboard is coming soon.</p>
  </div>
);

// Protected Route Component
interface ProtectedRouteProps {
  children: React.ReactNode;
  allowedRoles?: ('student' | 'teacher' | 'admin')[];
}

function ProtectedRoute({ children, allowedRoles }: ProtectedRouteProps) {
  const { user, isLoading, isAuthenticated } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return <Loading />;
  }

  if (!isAuthenticated || !user) {
    // Redirect to login with return URL
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  // Check role authorization
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    // Redirect to appropriate dashboard based on user's actual role
    switch (user.role) {
      case 'student':
        return <Navigate to="/dashboard" replace />;
      case 'teacher':
        return <Navigate to="/teacher/dashboard" replace />;
      case 'admin':
        return <Navigate to="/admin/dashboard" replace />;
      default:
        return <Navigate to="/login" replace />;
    }
  }

  return <>{children}</>;
}

// Public Route Component (for login/register pages)
function PublicRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading, user } = useAuth();

  if (isLoading) {
    return <Loading />;
  }

  if (isAuthenticated && user) {
    // Redirect to appropriate dashboard based on user's actual role
    switch (user.role) {
      case 'student':
        return <Navigate to="/dashboard" replace />;
      case 'teacher':
        return <Navigate to="/teacher/dashboard" replace />;
      case 'admin':
        return <Navigate to="/admin/dashboard" replace />;
      default:
        return <Navigate to="/login" replace />;
    }
  }

  return <>{children}</>;
}

function App() {
  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route path="/" element={<LandingPage />} />

        {/* Public routes - redirect to dashboard if already authenticated */}
        <Route
          path="/login"
          element={
            <PublicRoute>
              <Login />
            </PublicRoute>
          }
        />
        <Route
          path="/register"
          element={
            <PublicRoute>
              <Register />
            </PublicRoute>
          }
        />

        {/* Student protected routes */}
        <Route
          element={
            <ProtectedRoute allowedRoles={['student']}>
              <DashboardLayout />
            </ProtectedRoute>
          }
        >
          <Route path="/dashboard" element={<StudentDashboard />} />
          <Route path="/dashboard/learning" element={<LearningPage />} />
          <Route path="/dashboard/reports" element={<ReportsPage />} />
          <Route path="/dashboard/testing" element={<TestingPage />} />
          <Route path="/dashboard/ai-quiz" element={<AIQuizPage />} />
          <Route path="/profile" element={<StudentProfile />} />
        </Route>

        {/* Teacher protected routes */}
        <Route
          element={
            <ProtectedRoute allowedRoles={['teacher']}>
              <DashboardLayout />
            </ProtectedRoute>
          }
        >
          <Route path="/teacher/dashboard" element={<TeacherDashboardPlaceholder />} />
        </Route>

        {/* Admin protected routes */}
        <Route
          element={
            <ProtectedRoute allowedRoles={['admin']}>
              <DashboardLayout />
            </ProtectedRoute>
          }
        >
          <Route path="/admin/dashboard" element={<AdminDashboardPlaceholder />} />
        </Route>

        {/* Catch-all redirect */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}

export default App;