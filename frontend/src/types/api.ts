export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
  is_demo: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface Company {
  id: number;
  name: string;
  website?: string | null;
  industry?: string | null;
  company_stage?: string | null;
  headquarters?: string | null;
  description?: string | null;
}

export interface ScoreBreakdown {
  retrieval_score: number;
  skill_coverage: number;
  experience_compatibility: number;
  preference_alignment: number;
  freshness_score: number;
  final_score: number;
  bm25_score?: number | null;
  semantic_similarity?: number | null;
  rrf_score?: number | null;
  cross_encoder_score?: number | null;
}

export interface JobSummary {
  id: number;
  source: string;
  external_id: string;
  title: string;
  company: Company;
  location: string;
  employment_type: string;
  work_mode: string;
  experience_required: number;
  experience_level: string;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: string | null;
  original_url?: string | null;
  is_demo_data: boolean;
  posted_at: string;
  skills: string[];
  matched_skills: string[];
  missing_skills: string[];
  match_score?: number | null;
  score_breakdown?: ScoreBreakdown | null;
  explanation?: string | null;
  is_saved: boolean;
  application_status?: string | null;
}

export interface JobDetail extends JobSummary {
  description: string;
  responsibilities: string[];
  requirements: string[];
  similar_jobs: JobSummary[];
}

export interface SearchDebugStage {
  stage: string;
  candidate_count: number;
  latency_ms: number;
  notes: string;
}

export interface SearchResponse {
  query: string;
  mode: string;
  items: JobSummary[];
  total: number;
  latency_ms: number;
  pipeline_stages: SearchDebugStage[];
  retrieval_explanation: string;
}

export interface JobListResponse {
  items: JobSummary[];
  total: number;
  limit: number;
  offset: number;
  next_cursor?: number | null;
  latency_ms: number;
}

export interface ProjectItem {
  name: string;
  description: string;
  technologies: string[];
  url?: string | null;
}

export interface WorkExperienceItem {
  company: string;
  role: string;
  duration: string;
  highlights: string;
}

export interface Profile {
  user_id: number;
  full_name: string;
  email: string;
  headline?: string | null;
  education?: string | null;
  degree_field?: string | null;
  graduation_year?: number | null;
  experience_years: number;
  experience_level: string;
  bio?: string | null;
  skills: string[];
  preferred_roles: string[];
  preferred_locations: string[];
  projects: ProjectItem[];
  work_experience: WorkExperienceItem[];
  resume_filename?: string | null;
  resume_extracted_at?: string | null;
}

export interface Preferences {
  preferred_roles: string[];
  preferred_locations: string[];
  work_modes: string[];
  employment_types: string[];
  preferred_company_stages: string[];
  min_salary?: number | null;
  salary_currency: string;
  remote_only: boolean;
}

export interface ResumeExtractionPreview {
  filename: string;
  raw_text_preview: string;
  extracted_education?: string | null;
  extracted_degree_field?: string | null;
  extracted_graduation_year?: number | null;
  extracted_skills: string[];
  extracted_projects: Record<string, unknown>[];
  warnings: string[];
}

export interface SavedJob {
  id: number;
  job_id: number;
  created_at: string;
  job: JobSummary;
}

export interface Application {
  id: number;
  job_id: number;
  status: "saved" | "applied" | "interviewing" | "offer" | "rejected";
  notes?: string | null;
  applied_at?: string | null;
  created_at: string;
  updated_at: string;
  job: JobSummary;
}

export interface Conversation {
  id: number;
  title: string;
  summary?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ToolTraceItem {
  tool_name: string;
  arguments: Record<string, unknown>;
  summary: string;
  status: string;
  latency_ms: number;
}

export interface ChatMessage {
  id: number;
  conversation_id: number;
  role: "user" | "assistant";
  content: string;
  referenced_job_ids: number[];
  tool_trace: ToolTraceItem[];
  follow_ups: string[];
  provider_label?: string | null;
  created_at: string;
}

export interface MemoryItem {
  id: number;
  category: string;
  content: string;
  source_type: "user_stated" | "inferred" | string;
  confidence: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface IngestionRun {
  id: number;
  source: string;
  status: string;
  records_fetched: number;
  records_inserted: number;
  records_updated: number;
  records_skipped: number;
  embeddings_computed: number;
  embedding_model?: string | null;
  error_message?: string | null;
  started_at: string;
  completed_at?: string | null;
}

export interface EvaluationResultItem {
  id: number;
  mode: string;
  query_id: string;
  query_text: string;
  precision_at_k?: number | null;
  recall_at_k?: number | null;
  mrr?: number | null;
  ndcg_at_k?: number | null;
  latency_ms?: number | null;
  passed?: boolean | null;
  details_json: Record<string, unknown>;
}

export interface EvaluationRun {
  id: number;
  eval_type: string;
  dataset_name: string;
  sample_count: number;
  top_k: number;
  metrics_json: Record<string, unknown>;
  status: string;
  created_at: string;
  results: EvaluationResultItem[];
}

export interface SystemStatus {
  api_status: string;
  postgres_connected: boolean;
  vector_backend: string;
  pgvector_enabled: boolean;
  redis_enabled: boolean;
  redis_connected?: boolean | null;
  embedding_model: string;
  embedding_dimension: number;
  embedding_model_loaded: boolean;
  llm_provider: string;
  llm_configured: boolean;
  llm_model?: string | null;
  active_job_count: number;
  total_job_count: number;
  bm25_corpus_size: number;
  last_ingestion?: IngestionRun | null;
  last_evaluation?: EvaluationRun | null;
}
