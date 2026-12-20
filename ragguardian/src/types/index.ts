// ─── Threat / Security Types ───
export type SeverityLevel = 'critical' | 'high' | 'medium' | 'low';
export type ThreatStatus = 'blocked' | 'allowed' | 'flagged';

export interface Threat {
  id: string;
  time: string;
  prompt: string;
  attackType: string;
  severity: SeverityLevel;
  status: ThreatStatus;
}

// ─── Request Types ───
export type RequestResult = 'clean' | 'flagged' | 'blocked';

export interface RecentRequest {
  id: string;
  time: string;
  prompt: string;
  result: RequestResult;
}

// ─── Document Types ───
export type DocumentStatus = 'processing' | 'indexed' | 'failed';

export interface Document {
  id: string;
  name: string;
  size: string;
  sizeBytes: number;
  uploadDate: string;
  status: DocumentStatus;
}

// ─── Stats Types ───
export interface StatCard {
  id: string;
  label: string;
  value: string | number;
  delta?: string;
  deltaType?: 'up' | 'down' | 'neutral';
  iconName: string;
  accentColor: string;
}

// ─── Prompt Analysis Types ───
export type RiskLevel = 'safe' | 'low' | 'medium' | 'high' | 'critical';

export interface AttackDetected {
  type: string;
  confidence: number;
}

export interface PromptAnalysisResult {
  securityScore: number;
  riskLevel: RiskLevel;
  detectedAttacks: AttackDetected[];
  recommendations: string[];
  analysisTime: string;
}

// ─── Live Backend API Types (POST /analyze) ───
export type MatchType = 'exact' | 'regex' | 'fuzzy';

export interface DetectedThreat {
  detector: string;
  attackType: string;
  label: string;
  severity: SeverityLevel;
  matchType: MatchType;
  matchedPattern: string;
  matchedText: string;
  confidence: number;
  explanation: string;
}

export interface PiiFinding {
  piiType: string;
  label: string;
  count: number;
  severity: SeverityLevel;
}

export interface PiiResult {
  hasPii: boolean;
  findings: PiiFinding[];
  redactedText: string;
}

export interface SecurityAnalysisResult {
  prompt: string;
  riskLevel: SeverityLevel;
  securityScore: number;
  blocked: boolean;
  detectedThreats: DetectedThreat[];
  explanation: string;
  recommendations: string[];
  analysisTimeMs: number;
  pii?: PiiResult;
}
