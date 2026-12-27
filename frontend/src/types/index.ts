export interface OverviewMetrics {
  total_ndr_events: number
  customers_contacted: number
  conversations_in_progress: number
  successfully_resolved: number
  rescued_shipments: number
  rto_confirmed: number
  rescue_percentage: number
  median_time_to_resolve_minutes: number
  avg_time_to_resolve_minutes: number
  estimated_rto_cost_avoided_inr: number
  total_ai_cost_inr: number
  ai_cost_per_rescued_shipment_inr: number
}

export interface AnalyticsData extends OverviewMetrics {
  contact_rate: number
  resolution_rate: number
  rto_rate: number
  performance_by_language: {
    language: string
    total: number
    rescued: number
    rto: number
    rescue_rate: number
  }[]
  performance_by_reason: {
    reason_code: string
    total: number
    rescued: number
    rto: number
    rescue_rate: number
  }[]
}

export interface NdrListItem {
  ndr_id: string
  awb: string
  brand: string
  customer_name: string
  customer_phone_masked: string
  address_masked: string
  reason_code: string
  courier_remark: string
  attempt_no: number
  attempted_at: string | null
  payment_mode: string
  cod_amount: number
  tms_status: string
  language: string
  status: string
  conversation_id: string | null
  assigned_agent: string
  human_takeover: boolean
  last_activity: string | null
}

export interface ChatMessage {
  id: number
  sender: 'ai' | 'customer' | 'human_agent' | 'system'
  text: string
  language?: string
  created_at: string
}

export interface NdrDetail {
  shipment: {
    ndr_id: string
    awb: string
    brand: string
    reason_code: string
    courier_remark: string
    attempt_no: number
    attempted_at: string | null
    payment_mode: string
    cod_amount: number
    payment_link: string | null
    tms_status: string
    next_attempt: { date: string; slot: string } | null
    customer_name: string
    customer_phone_masked: string
    address_masked: string
    items: { sku: string; name: string; qty: number }[]
  }
  conversation: {
    id: string
    status: string
    language: string
    human_takeover: boolean
    ai_paused: boolean
    assigned_agent: string
    extracted_intent: string | null
    structured_outcome: Record<string, unknown> | null
    validation_status: string
    tms_write_status: string
    estimated_cost_inr: number
    messages: ChatMessage[]
  } | null
  timeline: {
    id: number
    event_type: string
    detail: string
    operation_id: string | null
    created_at: string
  }[]
  write_operations: {
    id: string
    operation_type: string
    idempotency_key: string
    status: string
    attempts: number
    last_error: string | null
    created_at: string
  }[]
}
