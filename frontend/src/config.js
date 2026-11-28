// Set VITE_USE_MOCK=true (or flip this) to build against src/mock/sampleResponse.json
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'
export const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'
