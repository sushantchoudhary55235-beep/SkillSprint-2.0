import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { AuthProvider, useAuth } from '../src/context/AuthContext';
import { Login } from '../src/pages/Login';
import { Register } from '../src/pages/Register';
import { api } from '../src/services/api';
import { supabaseAuth } from '../src/services/supabase';
import { vi, type Mocked } from 'vitest';

// Mock the API service
vi.mock('../src/services/api', () => ({
  api: {
    login: vi.fn(),
    registerStudent: vi.fn(),
    registerTeacher: vi.fn(),
    logout: vi.fn(),
    getCurrentUser: vi.fn(),
    setToken: vi.fn(),
    getToken: vi.fn(),
  },
}));

vi.mock('../src/services/supabase', () => ({
  supabaseAuth: {
    isAuthenticated: vi.fn().mockResolvedValue(false),
    getSession: vi.fn().mockResolvedValue(null),
    getCurrentUser: vi.fn().mockResolvedValue(null),
    onAuthStateChange: vi.fn(() => ({ unsubscribe: vi.fn() })),
    login: vi.fn(),
    register: vi.fn().mockResolvedValue({ user: null, session: null }),
    logout: vi.fn().mockResolvedValue(undefined),
    resetPassword: vi.fn(),
    verifyEmail: vi.fn(),
  },
}));

vi.mock('../src/lib/supabase', () => ({
  isSupabaseConfigured: false,
  supabase: null,
  getSupabaseClient: vi.fn(),
}));

const mockApi = api as Mocked<typeof api>;

const waitForLoginReady = async () => {
  await waitFor(() => {
    expect(screen.getByRole('button', { name: 'Sign In' })).toBeEnabled();
  });
};

// Test wrapper with providers
const renderWithProviders = (component: React.ReactNode) => {
  return render(
    <BrowserRouter>
      <AuthProvider>
        {component}
      </AuthProvider>
    </BrowserRouter>
  );
};

describe('Login Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it('renders login form with all fields', async () => {
    renderWithProviders(<Login />);
    await waitForLoginReady();

    expect(screen.getByText('Welcome Back')).toBeInTheDocument();
    expect(screen.getByLabelText('Email')).toBeInTheDocument();
    expect(screen.getByLabelText('Password')).toBeInTheDocument();
    await waitForLoginReady();
    expect(screen.getByRole('button', { name: 'Sign In' })).toBeInTheDocument();
    expect(screen.getByText('Don\'t have an account?')).toBeInTheDocument();
  });

  it('shows validation errors for empty fields', async () => {
    renderWithProviders(<Login />);

    await waitForLoginReady();
    const submitButton = screen.getByRole('button', { name: 'Sign In' });
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Email is required')).toBeInTheDocument();
      expect(screen.getByText('Password is required')).toBeInTheDocument();
    });
  });

  it('shows validation error for invalid email format', async () => {
    renderWithProviders(<Login />);
    await waitForLoginReady();

    const emailInput = screen.getByLabelText('Email');
    fireEvent.change(emailInput, { target: { value: 'invalid-email' } });

    await waitForLoginReady();
    const submitButton = screen.getByRole('button', { name: 'Sign In' });
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Please enter a valid email address')).toBeInTheDocument();
    });
  });

  it('shows validation error for short password', async () => {
    renderWithProviders(<Login />);
    await waitForLoginReady();

    const emailInput = screen.getByLabelText('Email');
    fireEvent.change(emailInput, { target: { value: 'test@example.com' } });

    const passwordInput = screen.getByLabelText('Password');
    fireEvent.change(passwordInput, { target: { value: 'short' } });

    await waitForLoginReady();
    const submitButton = screen.getByRole('button', { name: 'Sign In' });
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Password must be at least 8 characters')).toBeInTheDocument();
    });
  });

  it('toggles password visibility', async () => {
    renderWithProviders(<Login />);
    await waitForLoginReady();

    const passwordInput = screen.getByLabelText('Password');
    expect(passwordInput).toHaveAttribute('type', 'password');

    const toggleButton = screen.getByRole('button', { name: /show password/i });
    fireEvent.click(toggleButton);

    expect(passwordInput).toHaveAttribute('type', 'text');
    expect(toggleButton).toHaveAttribute('aria-label', 'Hide password');
  });

  it('calls login API on valid submit', async () => {
    mockApi.login.mockResolvedValue({
      user: {
        id: '123',
        email: 'test@example.com',
        full_name: 'Test User',
        role: 'student',
        status: 'active',
        is_verified: true,
        created_at: new Date().toISOString(),
        last_login_at: null,
      },
      token: {
        access_token: 'mock-token',
        token_type: 'bearer',
        expires_in: 3600,
      },
    });

    renderWithProviders(<Login />);
    await waitForLoginReady();

    const emailInput = screen.getByLabelText('Email');
    fireEvent.change(emailInput, { target: { value: 'test@example.com' } });

    const passwordInput = screen.getByLabelText('Password');
    fireEvent.change(passwordInput, { target: { value: 'TestPass123!' } });

    await waitForLoginReady();
    const submitButton = screen.getByRole('button', { name: 'Sign In' });
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(mockApi.login).toHaveBeenCalledWith({
        email: 'test@example.com',
        password: 'TestPass123!',
        role: 'student',
        remember_me: false,
      });
    });
  });

  it('shows error message on failed login', async () => {
    mockApi.login.mockRejectedValue(new Error('Invalid email, password, or role'));

    renderWithProviders(<Login />);
    await waitForLoginReady();

    const emailInput = screen.getByLabelText('Email');
    fireEvent.change(emailInput, { target: { value: 'test@example.com' } });

    const passwordInput = screen.getByLabelText('Password');
    fireEvent.change(passwordInput, { target: { value: 'WrongPass123!' } });

    await waitForLoginReady();
    const submitButton = screen.getByRole('button', { name: 'Sign In' });
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Invalid email, password, or role')).toBeInTheDocument();
    });
  });

  it('shows loading state during login', async () => {
    let resolveLogin: (value: any) => void;
    mockApi.login.mockImplementation(() => new Promise(resolve => {
      resolveLogin = resolve;
    }));

    renderWithProviders(<Login />);
    await waitForLoginReady();

    const emailInput = screen.getByLabelText('Email');
    fireEvent.change(emailInput, { target: { value: 'test@example.com' } });

    const passwordInput = screen.getByLabelText('Password');
    fireEvent.change(passwordInput, { target: { value: 'TestPass123!' } });

    await waitForLoginReady();
    const submitButton = screen.getByRole('button', { name: 'Sign In' });
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(mockApi.login).toHaveBeenCalled();
    });
    expect(screen.getByText('Signing in...')).toBeInTheDocument();
    expect(submitButton).toBeDisabled();

    act(() => {
      resolveLogin!({
        user: { id: '1', email: 'test@example.com', full_name: 'Test', role: 'student', status: 'active', is_verified: true, created_at: new Date().toISOString(), last_login_at: null },
        token: { access_token: 'token', token_type: 'bearer', expires_in: 3600 },
      });
    });

    await waitFor(() => {
      expect(screen.queryByText('Signing in...')).not.toBeInTheDocument();
    });
  });
});

describe('Register Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it('renders register form with student role by default', () => {
    renderWithProviders(<Register />);

    expect(screen.getByText('Create Your Account')).toBeInTheDocument();
    expect(screen.getByText('Student')).toBeInTheDocument();
    expect(screen.getByText('Teacher')).toBeInTheDocument();
    expect(screen.getByLabelText('First Name')).toBeInTheDocument();
    expect(screen.getByLabelText('Last Name')).toBeInTheDocument();
    expect(screen.getByLabelText('Email')).toBeInTheDocument();
    expect(screen.getByLabelText('Student ID')).toBeInTheDocument();
    expect(screen.getByLabelText('Institution')).toBeInTheDocument();
    expect(screen.getByLabelText('Password')).toBeInTheDocument();
    expect(screen.getByLabelText('Confirm Password')).toBeInTheDocument();
    expect(screen.getByText('Create Account')).toBeInTheDocument();
  });

  it('switches to teacher form when teacher role selected', () => {
    renderWithProviders(<Register />);

    // By default student fields shown
    expect(screen.getByLabelText('Student ID')).toBeInTheDocument();
    expect(screen.queryByLabelText('Employee ID')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Department')).not.toBeInTheDocument();

    // Click teacher role
    const teacherButton = screen.getByText('Teacher');
    fireEvent.click(teacherButton);

    expect(screen.getByLabelText('Employee ID')).toBeInTheDocument();
    expect(screen.getByLabelText('Department')).toBeInTheDocument();
    expect(screen.queryByLabelText('Student ID')).not.toBeInTheDocument();
  });

  it('shows validation errors for empty fields', async () => {
    renderWithProviders(<Register />);

    const submitButton = screen.getByText('Create Account');
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('First name is required')).toBeInTheDocument();
      expect(screen.getByText('Last name is required')).toBeInTheDocument();
      expect(screen.getByText('Email is required')).toBeInTheDocument();
      expect(screen.getByText('Student ID is required')).toBeInTheDocument();
      expect(screen.getByText('Institution name is required')).toBeInTheDocument();
      expect(screen.getByText('Password is required')).toBeInTheDocument();
      expect(screen.getByText('Please confirm your password')).toBeInTheDocument();
      expect(screen.getByText('You must agree to the Terms of Service and Privacy Policy')).toBeInTheDocument();
    });
  });

  it('shows password strength requirements', async () => {
    renderWithProviders(<Register />);

    const passwordInput = screen.getByLabelText('Password');
    fireEvent.change(passwordInput, { target: { value: 'Aa1!' } });

    const submitButton = screen.getByText('Create Account');
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Password must be at least 8 characters')).toBeInTheDocument();
    });
  });

  it('requires uppercase letter in password', async () => {
    renderWithProviders(<Register />);

    const passwordInput = screen.getByLabelText('Password');
    fireEvent.change(passwordInput, { target: { value: 'testpass123!' } });

    const submitButton = screen.getByText('Create Account');
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Password must contain at least one uppercase letter')).toBeInTheDocument();
    });
  });

  it('requires lowercase letter in password', async () => {
    renderWithProviders(<Register />);

    const passwordInput = screen.getByLabelText('Password');
    fireEvent.change(passwordInput, { target: { value: 'TESTPASS123!' } });

    const submitButton = screen.getByText('Create Account');
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Password must contain at least one lowercase letter')).toBeInTheDocument();
    });
  });

  it('requires number in password', async () => {
    renderWithProviders(<Register />);

    const passwordInput = screen.getByLabelText('Password');
    fireEvent.change(passwordInput, { target: { value: 'TestPass!' } });

    const submitButton = screen.getByText('Create Account');
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Password must contain at least one number')).toBeInTheDocument();
    });
  });

  it('requires special character in password', async () => {
    renderWithProviders(<Register />);

    const passwordInput = screen.getByLabelText('Password');
    fireEvent.change(passwordInput, { target: { value: 'TestPass123' } });

    const submitButton = screen.getByText('Create Account');
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Password must contain at least one special character')).toBeInTheDocument();
    });
  });

  it('shows error when passwords do not match', async () => {
    renderWithProviders(<Register />);

    const passwordInput = screen.getByLabelText('Password');
    fireEvent.change(passwordInput, { target: { value: 'TestPass123!' } });

    const confirmInput = screen.getByLabelText('Confirm Password');
    fireEvent.change(confirmInput, { target: { value: 'DifferentPass123!' } });

    const submitButton = screen.getByText('Create Account');
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Passwords do not match')).toBeInTheDocument();
    });
  });

  it('toggles password visibility for both password fields', () => {
    renderWithProviders(<Register />);

    const passwordInput = screen.getByLabelText('Password');
    const confirmInput = screen.getByLabelText('Confirm Password');

    expect(passwordInput).toHaveAttribute('type', 'password');
    expect(confirmInput).toHaveAttribute('type', 'password');

    const toggleButton = screen.getByRole('button', { name: /show password/i });
    fireEvent.click(toggleButton);

    expect(passwordInput).toHaveAttribute('type', 'text');
    expect(confirmInput).toHaveAttribute('type', 'text');
  });

  it('calls registerStudent API on valid student submit', async () => {
    mockApi.registerStudent.mockResolvedValue({
      message: 'Student account created successfully',
      user_id: '123',
      email: 'john.doe@example.com',
      role: 'student',
      status: 'active',
      requires_approval: false,
    });

    mockApi.login.mockResolvedValue({
      user: {
        id: '123',
        email: 'john.doe@example.com',
        full_name: 'John Doe',
        role: 'student',
        status: 'active',
        is_verified: true,
        created_at: new Date().toISOString(),
        last_login_at: null,
      },
      token: {
        access_token: 'mock-token',
        token_type: 'bearer',
        expires_in: 3600,
      },
    });

    renderWithProviders(<Register />);

    // Fill form
    fireEvent.change(screen.getByLabelText('First Name'), { target: { value: 'John' } });
    fireEvent.change(screen.getByLabelText('Last Name'), { target: { value: 'Doe' } });
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'john.doe@example.com' } });
    fireEvent.change(screen.getByLabelText('Student ID'), { target: { value: 'STU123456' } });
    fireEvent.change(screen.getByLabelText('Institution'), { target: { value: 'Test University' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'TestPass123!' } });
    fireEvent.change(screen.getByLabelText('Confirm Password'), { target: { value: 'TestPass123!' } });

    const termsCheckbox = screen.getByLabelText(/i agree to the terms of service/i);
    fireEvent.click(termsCheckbox);

    const submitButton = screen.getByText('Create Account');
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(mockApi.registerStudent).toHaveBeenCalledWith({
        first_name: 'John',
        last_name: 'Doe',
        email: 'john.doe@example.com',
        student_id: 'STU123456',
        institution_name: 'Test University',
        password: 'TestPass123!',
        confirm_password: 'TestPass123!',
      });
    });
  });

  it('shows success message after student registration', async () => {
    mockApi.registerStudent.mockResolvedValue({
      message: 'Student account created successfully',
      user_id: '123',
      email: 'john.doe@example.com',
      role: 'student',
      status: 'active',
      requires_approval: false,
    });

    mockApi.login.mockResolvedValue({
      user: { id: '123', email: 'john.doe@example.com', full_name: 'John Doe', role: 'student', status: 'active', is_verified: true, created_at: new Date().toISOString(), last_login_at: null },
      token: { access_token: 'token', token_type: 'bearer', expires_in: 3600 },
    });

    renderWithProviders(<Register />);

    // Fill form
    fireEvent.change(screen.getByLabelText('First Name'), { target: { value: 'John' } });
    fireEvent.change(screen.getByLabelText('Last Name'), { target: { value: 'Doe' } });
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'john.doe@example.com' } });
    fireEvent.change(screen.getByLabelText('Student ID'), { target: { value: 'STU123456' } });
    fireEvent.change(screen.getByLabelText('Institution'), { target: { value: 'Test University' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'TestPass123!' } });
    fireEvent.change(screen.getByLabelText('Confirm Password'), { target: { value: 'TestPass123!' } });

    const termsCheckbox = screen.getByLabelText(/i agree to the terms of service/i);
    fireEvent.click(termsCheckbox);

    const submitButton = screen.getByText('Create Account');
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Registration Successful!')).toBeInTheDocument();
      expect(screen.getByText('Student account created successfully')).toBeInTheDocument();
    });
    expect(supabaseAuth.register).not.toHaveBeenCalled();
  });

  it('shows teacher approval note for teacher registration', () => {
    renderWithProviders(<Register />);

    const teacherButton = screen.getByText('Teacher');
    fireEvent.click(teacherButton);

    expect(screen.getByText(/teacher accounts require admin approval/i)).toBeInTheDocument();
  });

  it('calls registerTeacher API on valid teacher submit', async () => {
    mockApi.registerTeacher.mockResolvedValue({
      message: 'Teacher registration submitted for approval',
      user_id: '456',
      email: 'prof.smith@example.com',
      role: 'teacher',
      status: 'pending',
      requires_approval: true,
    });

    renderWithProviders(<Register />);

    // Select teacher role
    const teacherButton = screen.getByText('Teacher');
    fireEvent.click(teacherButton);

    // Fill form
    fireEvent.change(screen.getByLabelText('First Name'), { target: { value: 'Prof' } });
    fireEvent.change(screen.getByLabelText('Last Name'), { target: { value: 'Smith' } });
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'prof.smith@example.com' } });
    fireEvent.change(screen.getByLabelText('Employee ID'), { target: { value: 'EMP123456' } });
    fireEvent.change(screen.getByLabelText('Institution'), { target: { value: 'Test University' } });
    fireEvent.change(screen.getByLabelText('Department'), { target: { value: 'Computer Science' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'TestPass123!' } });
    fireEvent.change(screen.getByLabelText('Confirm Password'), { target: { value: 'TestPass123!' } });

    const termsCheckbox = screen.getByLabelText(/i agree to the terms of service/i);
    fireEvent.click(termsCheckbox);

    const submitButton = screen.getByText('Create Account');
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(mockApi.registerTeacher).toHaveBeenCalledWith({
        first_name: 'Prof',
        last_name: 'Smith',
        email: 'prof.smith@example.com',
        employee_id: 'EMP123456',
        institution_name: 'Test University',
        department: 'Computer Science',
        designation: undefined,
        password: 'TestPass123!',
        confirm_password: 'TestPass123!',
      });
    });
  });

  it('shows error message on failed registration', async () => {
    mockApi.registerStudent.mockRejectedValue(new Error('Email already registered'));

    renderWithProviders(<Register />);

    // Fill form
    fireEvent.change(screen.getByLabelText('First Name'), { target: { value: 'John' } });
    fireEvent.change(screen.getByLabelText('Last Name'), { target: { value: 'Doe' } });
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'john.doe@example.com' } });
    fireEvent.change(screen.getByLabelText('Student ID'), { target: { value: 'STU123456' } });
    fireEvent.change(screen.getByLabelText('Institution'), { target: { value: 'Test University' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'TestPass123!' } });
    fireEvent.change(screen.getByLabelText('Confirm Password'), { target: { value: 'TestPass123!' } });

    const termsCheckbox = screen.getByLabelText(/i agree to the terms of service/i);
    fireEvent.click(termsCheckbox);

    const submitButton = screen.getByText('Create Account');
    fireEvent.click(submitButton);

    await waitFor(() => {
      expect(screen.getByText('Email already registered')).toBeInTheDocument();
    });
  });
});

describe('AuthContext', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it('provides authentication state', async () => {
    const TestComponent = () => {
      const { user, token, isAuthenticated, isLoading } = useAuth();
      return (
        <div>
          <span data-testid="user">{user ? 'logged-in' : 'logged-out'}</span>
          <span data-testid="authenticated">{isAuthenticated ? 'yes' : 'no'}</span>
          <span data-testid="loading">{isLoading ? 'yes' : 'no'}</span>
        </div>
      );
    };

    renderWithProviders(<TestComponent />);

    await waitFor(() => {
      expect(screen.getByTestId('loading')).toHaveTextContent('no');
    });
    expect(screen.getByTestId('user')).toHaveTextContent('logged-out');
    expect(screen.getByTestId('authenticated')).toHaveTextContent('no');
  });

  it('login function updates auth state', async () => {
    mockApi.login.mockResolvedValue({
      user: {
        id: '123',
        email: 'test@example.com',
        full_name: 'Test User',
        role: 'student',
        status: 'active',
        is_verified: true,
        created_at: new Date().toISOString(),
        last_login_at: null,
      },
      token: {
        access_token: 'mock-token',
        token_type: 'bearer',
        expires_in: 3600,
      },
    });

    const TestComponent = () => {
      const { login, user, isAuthenticated } = useAuth();
      return (
        <div>
          <button onClick={() => login({ email: 'test@example.com', password: 'TestPass123!', role: 'student' })} data-testid="login-btn">
            Login
          </button>
          <span data-testid="user">{user?.email || 'none'}</span>
          <span data-testid="authenticated">{isAuthenticated ? 'yes' : 'no'}</span>
        </div>
      );
    };

    renderWithProviders(<TestComponent />);

    fireEvent.click(screen.getByTestId('login-btn'));

    await waitFor(() => {
      expect(screen.getByTestId('user')).toHaveTextContent('test@example.com');
      expect(screen.getByTestId('authenticated')).toHaveTextContent('yes');
    });
  });

  it('logout function clears auth state', async () => {
    mockApi.login.mockResolvedValue({
      user: { id: '123', email: 'test@example.com', full_name: 'Test User', role: 'student', status: 'active', is_verified: true, created_at: new Date().toISOString(), last_login_at: null },
      token: { access_token: 'mock-token', token_type: 'bearer', expires_in: 3600 },
    });

    mockApi.logout.mockResolvedValue(undefined);

    const TestComponent = () => {
      const { login, logout, user, isAuthenticated } = useAuth();
      return (
        <div>
          <button onClick={() => login({ email: 'test@example.com', password: 'TestPass123!', role: 'student' })} data-testid="login-btn">
            Login
          </button>
          <button onClick={logout} data-testid="logout-btn">
            Logout
          </button>
          <span data-testid="user">{user?.email || 'none'}</span>
          <span data-testid="authenticated">{isAuthenticated ? 'yes' : 'no'}</span>
        </div>
      );
    };

    renderWithProviders(<TestComponent />);

    // Login first
    fireEvent.click(screen.getByTestId('login-btn'));
    await waitFor(() => {
      expect(screen.getByTestId('user')).toHaveTextContent('test@example.com');
    });

    // Then logout
    fireEvent.click(screen.getByTestId('logout-btn'));

    await waitFor(() => {
      expect(screen.getByTestId('user')).toHaveTextContent('none');
      expect(screen.getByTestId('authenticated')).toHaveTextContent('no');
    });
  });
});
