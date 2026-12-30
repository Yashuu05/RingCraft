export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    request_id?: string;
  };
}

export interface CapabilitiesResponse {
  api_version: string;
  app_mode: 'LOCAL' | 'CLOUD' | 'TEST';
  execution_enabled: boolean;
  capabilities: Record<string, string>;
  supported_product_languages: string[];
  implemented_api_languages: string[];
}

export interface CloudPreferences {
  preferred_language: 'en' | 'hi';
  theme: 'light' | 'dark' | 'system';
  output_naming_preference: string;
  workflow_category_preference: string;
}

export interface CloudProfileRead {
  uid: string;
  display_name: string;
  photo_url: string | null;
  email: string | null;
  email_verified: boolean;
  preferences: CloudPreferences;
  created_at: string;
  updated_at: string;
}

export interface CloudProfileUpdate {
  display_name?: string;
  preferences?: Partial<CloudPreferences>;
}
