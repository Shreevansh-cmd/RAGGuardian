import type { SecurityAnalysisResult } from '@/types';

interface BackendThreatFinding {
  detector: string;
  attack_type: string;
  label: string;
  severity: 'low' | 'medium' | 'high' | 'critical';
  match_type: 'exact' | 'regex' | 'fuzzy';
  matched_pattern: string;
  matched_text: string;
  confidence: number;
  explanation: string;
}

interface BackendPiiFinding {
  pii_type: string;
  label: string;
  count: number;
  severity: 'low' | 'medium' | 'high' | 'critical';
}

interface BackendPiiResult {
  has_pii: boolean;
  findings: BackendPiiFinding[];
  redacted_text: string;
}

interface BackendAnalyzeResponse {
  prompt: string;
  risk_level: 'low' | 'medium' | 'high' | 'critical';
  security_score: number;
  blocked: boolean;
  detected_threats: BackendThreatFinding[];
  explanation: string;
  recommendations: string[];
  analysis_time_ms: number;
  pii?: BackendPiiResult;
}

/**
 * Sends a prompt to the FastAPI POST /analyze endpoint via Vite's /api dev proxy.
 */
export async function analyzePrompt(prompt: string): Promise<SecurityAnalysisResult> {
  let response: Response;

  try {
    response = await fetch('/api/analyze', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ prompt }),
    });
  } catch {
    throw new Error(
      'Unable to reach the RAGGuardian backend. Make sure FastAPI is running on http://127.0.0.1:8000.'
    );
  }

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}.`;
    try {
      const errorBody = await response.json();
      if (Array.isArray(errorBody?.detail) && errorBody.detail[0]?.msg) {
        detail = errorBody.detail[0].msg;
      } else if (typeof errorBody?.detail === 'string') {
        detail = errorBody.detail;
      }
    } catch {
      // Keep the fallback message if the error response is not JSON.
    }
    throw new Error(detail);
  }

  const data: BackendAnalyzeResponse = await response.json();

  return {
    prompt: data.prompt,
    riskLevel: data.risk_level,
    securityScore: data.security_score,
    blocked: data.blocked,
    detectedThreats: data.detected_threats.map((threat) => ({
      detector: threat.detector,
      attackType: threat.attack_type,
      label: threat.label,
      severity: threat.severity,
      matchType: threat.match_type,
      matchedPattern: threat.matched_pattern,
      matchedText: threat.matched_text,
      confidence: threat.confidence,
      explanation: threat.explanation,
    })),
    explanation: data.explanation,
    recommendations: data.recommendations,
    analysisTimeMs: data.analysis_time_ms,
    pii: data.pii
      ? {
          hasPii: data.pii.has_pii,
          findings: data.pii.findings.map((finding) => ({
            piiType: finding.pii_type,
            label: finding.label,
            count: finding.count,
            severity: finding.severity,
          })),
          redactedText: data.pii.redacted_text,
        }
      : undefined,
  };
}

/**
 * Simulates uploading a document to the backend.
 * Replace with real FormData + fetch() when backend is ready.
 */
export async function uploadDocument(_file: File): Promise<{ success: boolean; message: string }> {
  await new Promise((resolve) => setTimeout(resolve, 1200));
  return { success: true, message: 'Document uploaded successfully' };
}

/**
 * Simulates deleting a document by ID.
 */
export async function deleteDocument(_id: string): Promise<{ success: boolean }> {
  await new Promise((resolve) => setTimeout(resolve, 400));
  return { success: true };
}
