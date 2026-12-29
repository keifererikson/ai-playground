'use client';

import { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import {
  getModelsForProvider,
  getSettings,
  pickModel,
  Settings,
  Selection,
} from '@/app/lib/api';

const STORAGE_KEY = 'ai-playground-settings';

interface SettingsContextType {
  settings: Settings | null;
  isLoading: boolean;
  error: string | null;
  saveSettings: (selection: Selection) => Promise<void>;
}

const SettingsContext = createContext<SettingsContextType | undefined>(undefined);

function readSelection(): Selection | null {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null');
    const isValid =
      typeof saved?.provider === 'string' &&
      typeof saved?.model === 'string' &&
      typeof saved?.temperature === 'number';
    return isValid ? saved : null;
  } catch {
    return null;
  }
}

/** Apply a selection on top of the server's settings, replacing a model that no longer exists. */
async function applySelection(base: Settings, selection: Selection): Promise<Settings> {
  if (selection.provider === base.provider) {
    const model = pickModel(base.available_models, selection.model, base.model);
    return { ...base, ...selection, model };
  }
  const { models, default_model, embedding_model } = await getModelsForProvider(selection.provider);
  return {
    ...base,
    ...selection,
    model: pickModel(models, selection.model, default_model),
    embedding_model: embedding_model ?? null,
    available_models: models,
  };
}

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchInitialSettings = async () => {
      try {
        setIsLoading(true);
        const defaults = await getSettings();
        const saved = readSelection();
        const selection =
          saved && defaults.available_providers.includes(saved.provider) ? saved : defaults;
        const { provider, model, temperature } = selection;
        setSettings(await applySelection(defaults, { provider, model, temperature }));
        setError(null);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Unknown error');
      } finally {
        setIsLoading(false);
      }
    };
    fetchInitialSettings();
  }, []);

  const saveSettings = async (selection: Selection) => {
    if (!settings) return;
    const updated = await applySelection(settings, selection);
    setSettings(updated);
    try {
      const { provider, model, temperature } = updated;
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ provider, model, temperature }));
    } catch {
      // Storage can be blocked. The selection still applies until the page is closed.
    }
  };

  const value = { settings, isLoading, error, saveSettings };

  return (
    <SettingsContext.Provider value={value}>
      {children}
    </SettingsContext.Provider>
  );
}

export function useSettings() {
  const context = useContext(SettingsContext);
  if (context === undefined) {
    throw new Error('useSettings must be used within a SettingsProvider');
  }
  return context;
}
