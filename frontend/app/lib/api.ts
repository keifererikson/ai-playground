export interface Settings {
  provider: string;
  model: string;
  embedding_model: string | null;
  temperature: number;
  available_models: string[];
  available_providers: string[];
}

/** What a visitor can choose. Kept in their browser and sent with each request. */
export type Selection = Pick<Settings, 'provider' | 'model' | 'temperature'>;

export interface ProviderModels {
  models: string[];
  default_model?: string;
  embedding_model?: string | null;
}

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000';

export async function getSettings(): Promise<Settings> {
  const response = await fetch(`${API_BASE_URL}/api/v1/settings`)
  if (!response.ok) {
    throw new Error('Failed to fetch settings');
  }
  return response.json();
};

export async function getModelsForProvider(provider: string): Promise<ProviderModels> {
  const response = await fetch(`${API_BASE_URL}/api/v1/providers/${provider}/models`);
  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.detail || 'Failed to fetch models');
  }
  return response.json();
}

/** Use the wanted model if it is available, then the fallback, then any model. */
export function pickModel(models: string[], wanted: string, fallback?: string): string {
  if (models.includes(wanted)) return wanted;
  if (fallback && models.includes(fallback)) return fallback;
  return models[0] ?? '';
}

export async function testPrompt(prompt: string, selection: Selection, captchaToken: string): Promise<string> {
  const response = await fetch(`${API_BASE_URL}/api/v1/test`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Captcha-Token': captchaToken,
    },
    body: JSON.stringify({ prompt, ...selection }),
  });
  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.detail || 'Failed to get AI response');
  }
  const result = await response.json();
  return result.response;
}

export async function embedPrompt(text: string, provider: string, captchaToken: string): Promise<number[]> {
  const response = await fetch(`${API_BASE_URL}/api/v1/embed`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Captcha-Token': captchaToken,
    },
    body: JSON.stringify({ text, provider }),
  });
  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.detail || 'Failed to get embeddings');
  }
  const result = await response.json();
  return result;
}
