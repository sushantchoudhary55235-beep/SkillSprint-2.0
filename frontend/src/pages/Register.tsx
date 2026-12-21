import { useState, FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { supabaseAuth } from '../services/supabase';
import '../components/Navbar';
import '../components/Footer';
import './AuthPage.css';

type UserRole = 'student' | 'teacher';

interface FormErrors {
  firstName?: string;
  lastName?: string;
  email?: string;
  studentId?: string;
  employeeId?: string;
  institutionName?: string;
  department?: string;
  password?: string;
  confirmPassword?: string;
  terms?: string;
  role?: string;
  general?: string;
}

interface FormData {
  firstName: string;
  lastName: string;
  email: string;
  studentId: string;
  employeeId: string;
  institutionName: string;
  department: string;
  designation: string;
  password: string;
  confirmPassword: string;
  terms: boolean;
  role: UserRole;
}

const initialFormData: FormData = {
  firstName: '',
  lastName: '',
  email: '',
  studentId: '',
  employeeId: '',
  institutionName: '',
  department: '',
  designation: '',
  password: '',
  confirmPassword: '',
  terms: false,
  role: 'student',
};

export function Register() {
  const { registerStudent, registerTeacher } = useAuth();
  const navigate = useNavigate();
  const [isLoading, setIsLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [errors, setErrors] = useState<FormErrors>({});
  const [formData, setFormData] = useState<FormData>(initialFormData);
  const [registrationSuccess, setRegistrationSuccess] = useState(false);
  const [successMessage, setSuccessMessage] = useState('');


  const validateForm = (): boolean => {
    const newErrors: FormErrors = {};

    if (!formData.firstName.trim()) {
      newErrors.firstName = 'First name is required';
    } else if (formData.firstName.length < 2) {
      newErrors.firstName = 'First name must be at least 2 characters';
    }

    if (!formData.lastName.trim()) {
      newErrors.lastName = 'Last name is required';
    } else if (formData.lastName.length < 2) {
      newErrors.lastName = 'Last name must be at least 2 characters';
    }

    if (!formData.email.trim()) {
      newErrors.email = 'Email is required';
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) {
      newErrors.email = 'Please enter a valid email address';
    }

    if (formData.role === 'student') {
      if (!formData.studentId.trim()) {
        newErrors.studentId = 'Student ID is required';
      } else if (formData.studentId.length < 3) {
        newErrors.studentId = 'Student ID must be at least 3 characters';
      }
    }

    if (formData.role === 'teacher') {
      if (!formData.employeeId.trim()) {
        newErrors.employeeId = 'Employee ID is required';
      } else if (formData.employeeId.length < 3) {
        newErrors.employeeId = 'Employee ID must be at least 3 characters';
      }
    }

    if (!formData.institutionName.trim()) {
      newErrors.institutionName = 'Institution name is required';
    } else if (formData.institutionName.length < 3) {
      newErrors.institutionName = 'Institution name must be at least 3 characters';
    }

    if (formData.role === 'teacher' && !formData.department.trim()) {
      newErrors.department = 'Department is required for teachers';
    }

    if (!formData.password) {
      newErrors.password = 'Password is required';
    } else {
      if (formData.password.length < 8) {
        newErrors.password = 'Password must be at least 8 characters';
      }
      if (!/[A-Z]/.test(formData.password)) {
        newErrors.password = 'Password must contain at least one uppercase letter';
      }
      if (!/[a-z]/.test(formData.password)) {
        newErrors.password = 'Password must contain at least one lowercase letter';
      }
      if (!/[0-9]/.test(formData.password)) {
        newErrors.password = 'Password must contain at least one number';
      }
      if (!/[!@#$%^&*()_+\-=\[\]{}|;:,.<>?]/.test(formData.password)) {
        newErrors.password = 'Password must contain at least one special character';
      }
    }

    if (!formData.confirmPassword) {
      newErrors.confirmPassword = 'Please confirm your password';
    } else if (formData.password !== formData.confirmPassword) {
      newErrors.confirmPassword = 'Passwords do not match';
    }

    if (!formData.terms) {
      newErrors.terms = 'You must agree to the Terms of Service and Privacy Policy';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    const { name, value, type } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: type === 'checkbox' ? (e.target as HTMLInputElement).checked : value,
    }));
    // Clear error when user starts typing
    if (errors[name as keyof FormErrors]) {
      setErrors(prev => ({ ...prev, [name]: undefined }));
    }
  };

  const handleRoleChange = (role: UserRole) => {
    setFormData(prev => ({ ...prev, role }));
    setErrors(prev => ({ ...prev, role: undefined }));
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setErrors({});

    if (!validateForm()) {
      return;
    }

    setIsLoading(true);

    try {
      // First register with Supabase Auth
      const supabaseResult = await supabaseAuth.register(
        formData.email.trim(),
        formData.password
      );

      if (supabaseResult.session) {
        // Supabase registration created a session, user is logged in
        // Now register with the backend API
        let response;

        if (formData.role === 'student') {
          response = await registerStudent({
            first_name: formData.firstName.trim(),
            last_name: formData.lastName.trim(),
            email: formData.email.trim(),
            student_id: formData.studentId.trim(),
            institution_name: formData.institutionName.trim(),
            password: formData.password,
            confirm_password: formData.confirmPassword,
          });
        } else {
          response = await registerTeacher({
            first_name: formData.firstName.trim(),
            last_name: formData.lastName.trim(),
            email: formData.email.trim(),
            employee_id: formData.employeeId.trim(),
            institution_name: formData.institutionName.trim(),
            department: formData.department.trim() || undefined,
            designation: formData.designation.trim() || undefined,
            password: formData.password,
            confirm_password: formData.confirmPassword,
          });
        }

        setRegistrationSuccess(true);
        setSuccessMessage(response.message);
      } else {
        // Supabase registration was successful but no session (email verification required)
        // Still register with backend API
        let response;

        if (formData.role === 'student') {
          response = await registerStudent({
            first_name: formData.firstName.trim(),
            last_name: formData.lastName.trim(),
            email: formData.email.trim(),
            student_id: formData.studentId.trim(),
            institution_name: formData.institutionName.trim(),
            password: formData.password,
            confirm_password: formData.confirmPassword,
          });
        } else {
          response = await registerTeacher({
            first_name: formData.firstName.trim(),
            last_name: formData.lastName.trim(),
            email: formData.email.trim(),
            employee_id: formData.employeeId.trim(),
            institution_name: formData.institutionName.trim(),
            department: formData.department.trim() || undefined,
            designation: formData.designation.trim() || undefined,
            password: formData.password,
            confirm_password: formData.confirmPassword,
          });
        }

        setRegistrationSuccess(true);
        setSuccessMessage(response.message + ' Please check your email to verify your account.');
      }

      // Redirect to login page after showing success message
      setTimeout(() => {
        navigate('/login', { state: { registrationSuccess: true, message: successMessage, role: formData.role } });
      }, 2000);
    } catch (error) {
      setErrors({
        general: error instanceof Error ? error.message : 'Registration failed. Please try again.',
      });
    } finally {
      setIsLoading(false);
    }
  };

  if (registrationSuccess) {
    return (
      <div className="auth-page">
        <div className="auth-container">
          <div className="auth-card success-card">
            <div className="success-icon" aria-hidden="true">✓</div>
            <h1>Registration Successful!</h1>
            <p className="success-message">{successMessage}</p>
            {formData.role === 'teacher' && (
              <p className="teacher-note">
                Your teacher account is pending approval. You will be notified once approved.
              </p>
            )}
            <p className="auth-footer">
              Redirecting to login... <Link to="/login">Click here if not redirected</Link>
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="auth-page">
      <div className="auth-container">
        <div className="auth-card">
          <div className="auth-header">
            <h1>Create Your Account</h1>
            <p>Start your placement preparation journey today</p>
          </div>

          {/* Role Selection */}
          <div className="form-group role-selector">
            <label>Register As</label>
            <div className="role-options">
              <button
                type="button"
                className={`role-option ${formData.role === 'student' ? 'active' : ''}`}
                onClick={() => handleRoleChange('student')}
                disabled={isLoading}
              >
                <span className="role-icon">🎓</span>
                <span className="role-label">Student</span>
              </button>
              <button
                type="button"
                className={`role-option ${formData.role === 'teacher' ? 'active' : ''}`}
                onClick={() => handleRoleChange('teacher')}
                disabled={isLoading}
              >
                <span className="role-icon">👨‍🏫</span>
                <span className="role-label">Teacher</span>
              </button>
            </div>
            {errors.role && <span className="error-message">{errors.role}</span>}
          </div>

          {errors.general && (
            <div className="alert alert-error" role="alert">
              {errors.general}
            </div>
          )}

          <form className="auth-form" onSubmit={handleSubmit} noValidate>
            <div className="form-row">
              <div className="form-group">
                <label htmlFor="firstName">First Name</label>
                <input
                  type="text"
                  id="firstName"
                  name="firstName"
                  value={formData.firstName}
                  onChange={handleChange}
                  placeholder="John"
                  required
                  autoComplete="given-name"
                  className={errors.firstName ? 'input-error' : ''}
                  disabled={isLoading}
                />
                {errors.firstName && <span className="error-message">{errors.firstName}</span>}
              </div>
              <div className="form-group">
                <label htmlFor="lastName">Last Name</label>
                <input
                  type="text"
                  id="lastName"
                  name="lastName"
                  value={formData.lastName}
                  onChange={handleChange}
                  placeholder="Doe"
                  required
                  autoComplete="family-name"
                  className={errors.lastName ? 'input-error' : ''}
                  disabled={isLoading}
                />
                {errors.lastName && <span className="error-message">{errors.lastName}</span>}
              </div>
            </div>

            <div className="form-group">
              <label htmlFor="email">Email</label>
              <input
                type="email"
                id="email"
                name="email"
                value={formData.email}
                onChange={handleChange}
                placeholder="you@example.com"
                required
                autoComplete="email"
                className={errors.email ? 'input-error' : ''}
                disabled={isLoading}
              />
              {errors.email && <span className="error-message">{errors.email}</span>}
            </div>

            {formData.role === 'student' && (
              <div className="form-group">
                <label htmlFor="studentId">Student ID</label>
                <input
                  type="text"
                  id="studentId"
                  name="studentId"
                  value={formData.studentId}
                  onChange={handleChange}
                  placeholder="STU123456"
                  required
                  autoComplete="off"
                  className={errors.studentId ? 'input-error' : ''}
                  disabled={isLoading}
                />
                {errors.studentId && <span className="error-message">{errors.studentId}</span>}
              </div>
            )}

            {formData.role === 'teacher' && (
              <div className="form-group">
                <label htmlFor="employeeId">Employee ID</label>
                <input
                  type="text"
                  id="employeeId"
                  name="employeeId"
                  value={formData.employeeId}
                  onChange={handleChange}
                  placeholder="EMP123456"
                  required
                  autoComplete="off"
                  className={errors.employeeId ? 'input-error' : ''}
                  disabled={isLoading}
                />
                {errors.employeeId && <span className="error-message">{errors.employeeId}</span>}
              </div>
            )}

            <div className="form-group">
              <label htmlFor="institutionName">Institution</label>
              <input
                type="text"
                id="institutionName"
                name="institutionName"
                value={formData.institutionName}
                onChange={handleChange}
                placeholder="University Name"
                required
                autoComplete="organization"
                className={errors.institutionName ? 'input-error' : ''}
                disabled={isLoading}
              />
              {errors.institutionName && <span className="error-message">{errors.institutionName}</span>}
            </div>

            {formData.role === 'teacher' && (
              <div className="form-group">
                <label htmlFor="department">Department</label>
                <input
                  type="text"
                  id="department"
                  name="department"
                  value={formData.department}
                  onChange={handleChange}
                  placeholder="Computer Science"
                  required
                  autoComplete="off"
                  className={errors.department ? 'input-error' : ''}
                  disabled={isLoading}
                />
                {errors.department && <span className="error-message">{errors.department}</span>}
              </div>
            )}

            {formData.role === 'teacher' && (
              <div className="form-group">
                <label htmlFor="designation">Designation (Optional)</label>
                <input
                  type="text"
                  id="designation"
                  name="designation"
                  value={formData.designation}
                  onChange={handleChange}
                  placeholder="Assistant Professor"
                  autoComplete="off"
                  disabled={isLoading}
                />
              </div>
            )}

            <div className="form-group">
              <label htmlFor="password">Password</label>
              <div className="password-input-wrapper">
                <input
                  type={showPassword ? 'text' : 'password'}
                  id="password"
                  name="password"
                  value={formData.password}
                  onChange={handleChange}
                  placeholder="••••••••"
                  required
                  autoComplete="new-password"
                  className={errors.password ? 'input-error' : ''}
                  disabled={isLoading}
                />
                <button
                  type="button"
                  className="password-toggle"
                  onClick={() => setShowPassword(!showPassword)}
                  disabled={isLoading}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? '🙈' : '👁️'}
                </button>
              </div>
              {errors.password && <span className="error-message">{errors.password}</span>}
              <div className="password-requirements">
                <span>Requirements: 8+ chars, uppercase, lowercase, number, special character</span>
              </div>
            </div>

            <div className="form-group">
              <label htmlFor="confirmPassword">Confirm Password</label>
              <input
                type={showPassword ? 'text' : 'password'}
                id="confirmPassword"
                name="confirmPassword"
                value={formData.confirmPassword}
                onChange={handleChange}
                placeholder="••••••••"
                required
                autoComplete="new-password"
                className={errors.confirmPassword ? 'input-error' : ''}
                disabled={isLoading}
              />
              {errors.confirmPassword && <span className="error-message">{errors.confirmPassword}</span>}
            </div>

            <div className="form-group">
              <label className="checkbox-label">
                <input
                  type="checkbox"
                  name="terms"
                  checked={formData.terms}
                  onChange={handleChange}
                  required
                  disabled={isLoading}
                />
                <span>
                  I agree to the <a href="#" target="_blank" rel="noopener noreferrer">Terms of Service</a> and <a href="#" target="_blank" rel="noopener noreferrer">Privacy Policy</a>
                </span>
              </label>
              {errors.terms && <span className="error-message">{errors.terms}</span>}
            </div>

            <button
              type="submit"
              className="btn btn-primary btn-block"
              disabled={isLoading}
            >
              {isLoading ? 'Creating Account...' : 'Create Account'}
            </button>
          </form>

          <p className="auth-footer">
            Already have an account? <Link to="/login">Sign in</Link>
          </p>

          {formData.role === 'teacher' && (
            <div className="teacher-info">
              <p><strong>Note:</strong> Teacher accounts require admin approval. You will not be able to log in until your account is approved.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
