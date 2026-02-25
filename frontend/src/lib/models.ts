/**
 * Lista compartida de modelos LLM para BlenderAgent Studio.
 * Fuente única: usada por ModelSelector (ChatPanel) y SettingsModal.
 * Fuente de datos: OpenRouter API (Feb 2026) + providers directos.
 * Actualizado: 2026-02-24
 */

export interface ModelOption {
  value: string
  label: string
  provider: string
  context?: string
  pricing?: string
}

export const MODELS: ModelOption[] = [
  // ── Recomendados para 3D / Blender ──
  { value: 'gemini/gemini-3-pro-preview', label: '⭐ Gemini 3 Pro — Mejor para 3D', provider: 'google', context: '1M', pricing: '$2/$8' },
  { value: 'gemini/gemini-3-flash-preview', label: '⭐ Gemini 3 Flash — Rápido + barato', provider: 'google', context: '1M', pricing: '$0.075/$0.3' },
  { value: 'claude-sonnet-4-20250514', label: '⭐ Claude Sonnet 4 — Buen planner', provider: 'anthropic', context: '200K', pricing: '$3/$15' },

  // ── Google Gemini (directo) ──
  { value: 'gemini/gemini-3.1-pro-preview', label: 'Gemini 3.1 Pro (lento, caro)', provider: 'google', context: '1M', pricing: '$2/$12' },
  { value: 'gemini/gemini-2.5-pro', label: 'Gemini 2.5 Pro', provider: 'google', context: '1M', pricing: '$1.25/$10' },
  { value: 'gemini/gemini-2.5-flash', label: 'Gemini 2.5 Flash', provider: 'google', context: '1M', pricing: '$0.15/$0.6' },
  { value: 'gemini/gemini-2.5-flash-lite', label: 'Gemini 2.5 Flash-Lite', provider: 'google', context: '1M', pricing: '$0.075/$0.15' },

  // ── Anthropic (directo) ──
  { value: 'claude-opus-4-6', label: 'Claude Opus 4.6', provider: 'anthropic', context: '256K', pricing: '$5/$25' },
  { value: 'claude-sonnet-4-6', label: 'Claude Sonnet 4.6', provider: 'anthropic', context: '1M', pricing: '$3/$15' },
  { value: 'claude-haiku-4-5-20251001', label: 'Claude Haiku 4.5 — Runner rápido', provider: 'anthropic', context: '200K', pricing: '$1/$5' },

  // ── OpenAI (directo) ──
  { value: 'gpt-5.2', label: 'GPT-5.2 Codex', provider: 'openai', context: '1M', pricing: '$1.75/$14' },
  { value: 'gpt-5.2-pro', label: 'GPT-5.2 Pro', provider: 'openai', context: '128K', pricing: '$21/$168' },
  { value: 'gpt-5', label: 'GPT-5 — Alto pass rate 3D', provider: 'openai', context: '128K', pricing: '$2/$10' },
  { value: 'gpt-5-mini', label: 'GPT-5 Mini', provider: 'openai', context: '128K', pricing: '$0.40/$1.60' },
  { value: 'gpt-4.1', label: 'GPT-4.1', provider: 'openai', context: '1M', pricing: '$2/$8' },
  { value: 'gpt-4o', label: 'GPT-4o', provider: 'openai', context: '128K', pricing: '$2.5/$10' },
  { value: 'o3', label: 'o3 (Reasoning)', provider: 'openai', context: '200K', pricing: '$10/$40' },
  { value: 'o4-mini', label: 'o4-mini (Reasoning)', provider: 'openai', context: '200K', pricing: '$1.1/$4.4' },

  // ── OpenRouter (multi-modelo) ──
  { value: 'openrouter/google/gemini-3-pro-preview', label: '⭐ Gemini 3 Pro (OpenRouter)', provider: 'openrouter', context: '1M', pricing: '$2/$8' },
  { value: 'openrouter/google/gemini-3-flash-preview', label: '⭐ Gemini 3 Flash (OpenRouter)', provider: 'openrouter', context: '1M', pricing: '$0.075/$0.3' },
  { value: 'openrouter/anthropic/claude-opus-4-6', label: 'Claude Opus 4.6 (OpenRouter)', provider: 'openrouter', context: '256K', pricing: '$5/$25' },
  { value: 'openrouter/anthropic/claude-sonnet-4-6', label: 'Claude Sonnet 4.6 (OpenRouter)', provider: 'openrouter', context: '1M', pricing: '$3/$15' },
  { value: 'openrouter/anthropic/claude-sonnet-4', label: 'Claude Sonnet 4 (OpenRouter)', provider: 'openrouter', context: '200K', pricing: '$3/$15' },
  { value: 'openrouter/anthropic/claude-haiku-4-5', label: 'Claude Haiku 4.5 (OpenRouter)', provider: 'openrouter', context: '200K', pricing: '$1/$5' },
  { value: 'openrouter/openai/gpt-5.2', label: 'GPT-5.2 (OpenRouter)', provider: 'openrouter', context: '128K', pricing: '$1.75/$14' },
  { value: 'openrouter/openai/gpt-5', label: 'GPT-5 (OpenRouter)', provider: 'openrouter', context: '128K', pricing: '$2/$10' },
  { value: 'openrouter/openai/gpt-4.1', label: 'GPT-4.1 (OpenRouter)', provider: 'openrouter', context: '1M', pricing: '$2/$8' },
  { value: 'openrouter/google/gemini-2.5-pro', label: 'Gemini 2.5 Pro (OpenRouter)', provider: 'openrouter', context: '1M', pricing: '$1.25/$10' },
  { value: 'openrouter/google/gemini-2.5-flash', label: 'Gemini 2.5 Flash (OpenRouter)', provider: 'openrouter', context: '1M', pricing: '$0.15/$0.6' },
  { value: 'openrouter/qwen/qwen3.5-plus-2026-02-15', label: 'Qwen 3.5 Plus (OpenRouter)', provider: 'openrouter', context: '1M', pricing: '$0.40/$2.40' },
  { value: 'openrouter/qwen/qwen3-coder-next', label: 'Qwen 3 Coder Next (OpenRouter)', provider: 'openrouter', context: '1M', pricing: '$0.12/$0.75' },
  { value: 'openrouter/deepseek/deepseek-chat-v3-0324', label: 'DeepSeek V3 (OpenRouter)', provider: 'openrouter', context: '128K', pricing: '$0.28/$1.10' },
  { value: 'openrouter/meta-llama/llama-3.3-70b-instruct', label: 'Llama 3.3 70B (OpenRouter)', provider: 'openrouter', context: '128K', pricing: '$0.12/$0.30' },

  // ── Local ──
  { value: 'ollama/qwen2.5-coder:32b', label: 'Qwen 2.5 Coder 32B (Local)', provider: 'ollama', context: '128K', pricing: 'gratis' },
  { value: 'ollama/llama3.2', label: 'Llama 3.2 (Local)', provider: 'ollama', context: '128K', pricing: 'gratis' },
]

export const PROVIDER_COLORS: Record<string, string> = {
  google: 'text-blue-400',
  anthropic: 'text-orange-400',
  openai: 'text-green-400',
  openrouter: 'text-purple-400',
  ollama: 'text-gray-400',
}

export const PROVIDER_LABELS: Record<string, string> = {
  google: 'Google',
  anthropic: 'Anthropic',
  openai: 'OpenAI',
  openrouter: 'OpenRouter',
  ollama: 'Local (Ollama)',
}

export function getModelShort(value: string): string {
  const model = MODELS.find((m) => m.value === value)
  return model?.label ?? value.split('/').pop() ?? value
}

export function getModelProvider(value: string): string {
  const model = MODELS.find((m) => m.value === value)
  return model?.provider ?? 'openrouter'
}
