import { supabase, isSupabaseConfigured } from '../lib/supabase';

export interface SupabaseSession {
  access_token: string;
  expires_at: number;
  token_type: string;
  user: {
    id: string;
    email: string;
    email_verified: boolean;
    created_at: string;
  };
}

export interface SupabaseUser {
  id: string;
  email: string;
  email_verified: boolean;
  created_at: string;
}

class SupabaseAuthService {
  async getSession(): Promise<SupabaseSession | null> {
    if (!isSupabaseConfigured) return null;
    const { data, error } = await supabase.auth.getSession();
    if (error) return null;
    return data.session as unknown as SupabaseSession | null;
  }

  async isAuthenticated(): Promise<boolean> {
    const session = await this.getSession();
    return Boolean(session?.access_token);
  }

  async getCurrentUser(): Promise<SupabaseUser | null> {
    if (!isSupabaseConfigured) return null;
    const { data, error } = await supabase.auth.getUser();
    if (error || !data.user) return null;
    return {
      id: data.user.id,
      email: data.user.email || '',
      email_verified: Boolean(data.user.email_confirmed_at),
      created_at: data.user.created_at || '',
    } as unknown as SupabaseUser;
  }

  async login(email: string, password: string): Promise<SupabaseSession> {
    if (!isSupabaseConfigured) {
      throw new Error('Supabase is not configured');
    }
    const { data, error } = await supabase.auth.signInWithPassword({
      email,
      password,
    });
    if (error) throw error;
    if (!data.session) throw new Error('No session returned');
    return data.session as unknown as SupabaseSession;
  }

  async register(
    email: string,
    password: string,
    options?: { redirectTo?: string }
  ): Promise<{ user: SupabaseUser; session: SupabaseSession | null }> {
    if (!isSupabaseConfigured) {
      throw new Error('Supabase is not configured');
    }
    const { data, error } = await supabase.auth.signUp({
      email,
      password,
      options: options ? { emailRedirectTo: options.redirectTo } : undefined,
    });
    return {
      user: (data.user as unknown as SupabaseUser),
      session: (data.session as unknown as SupabaseSession) || null,
    };
    return {
      user: (data.user as unknown as SupabaseUser),
      session: (data.session as unknown as SupabaseSession) || null,
    };
    if (error) throw error;
    return {
      user: data.user as unknown as SupabaseUser,
      session: (data.session as unknown as SupabaseSession) || null,
    };
  }

  async logout(): Promise<void> {
    if (!isSupabaseConfigured) return;
    const { error } = await supabase.auth.signOut();
    if (error) throw error;
  }

  async resetPassword(email: string): Promise<void> {
    if (!isSupabaseConfigured) {
      throw new Error('Supabase is not configured');
    }
    const { error } = await supabase.auth.resetPasswordForEmail(email, {
      redirectTo: import.meta.env.VITE_SUPABASE_URL || undefined,
    });
    if (error) throw error;
  }

  async verifyEmail(token: string, email: string): Promise<boolean> {
    if (!isSupabaseConfigured) return false;
    const { error } = await supabase.auth.verifyOtp({
      token,
      type: 'email',
      email: email,
    });
    return !error;
  }

  onAuthStateChange(
    callback: (event: string, session: SupabaseSession | null) => void
  ) {
    if (!isSupabaseConfigured) return { unsubscribe: () => {} };
    const { data: { subscription } } = supabase.auth.onAuthStateChange((event, session) => {
      callback(event, session as unknown as SupabaseSession | null);
    });
    return { unsubscribe: subscription.unsubscribe };
  }
}

export const supabaseAuth = new SupabaseAuthService();
