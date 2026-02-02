export interface TenderSummary {
  id: string;
  title: string;
  buyer_name: string;
  deadline: string | null;
  estimated_value: number | null;
  currency: string;
  win_probability: number | null;
  verdict: string | null;
  cpv_codes: string[];
  analyzed: boolean;
  created_at: string | null;
}

export interface TenderDetail extends TenderSummary {
  description: string;
  buyer_org_id: string;
  publication_date: string | null;
  procedure_type: string;
  notice_type: string;
  location_text: string;
  nuts_codes: string[];
  kill_check_passed: boolean | null;
  kill_check_reasons: string[];
  min_revenue_requirement: number | null;
  required_certifications: string[];
  in_house_requirement: boolean;
  award_criteria: AwardCriterion[];
  price_weight: number | null;
  quality_weight: number | null;
  environment_weight: number | null;
  green_rule_compliant: boolean | null;
  poison_pills: PoisonPill[];
  golden_nuggets: GoldenNugget[];
  strategy_angle: string;
  qa_questions: string[];
  full_analysis: string;
  source_url: string;
  updated_at: string | null;
}

export interface AwardCriterion {
  name: string;
  weight: number;
  description: string;
}

export interface PoisonPill {
  description: string;
  severity: string;
  detail: string;
}

export interface GoldenNugget {
  description: string;
  advantage_type: string;
  detail: string;
}

export interface TenderListResponse {
  tenders: TenderSummary[];
  total: number;
  page: number;
  per_page: number;
}

export interface DashboardStats {
  total_tenders: number;
  analyzed: number;
  bid_recommended: number;
  high_confidence: number;
  average_win_probability: number | null;
}

export interface PollStatus {
  last_poll: string | null;
  next_poll: string | null;
  total_tenders: number;
  new_since_last_poll: number;
  status: string;
}
