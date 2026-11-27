ALTER TABLE ai_usage_events
    ADD COLUMN IF NOT EXISTS requested_model VARCHAR(160),
    ADD COLUMN IF NOT EXISTS actual_model VARCHAR(160),
    ADD COLUMN IF NOT EXISTS fallback_reason VARCHAR(120),
    ADD COLUMN IF NOT EXISTS estimated_cost NUMERIC(18,10),
    ADD COLUMN IF NOT EXISTS campaign_id VARCHAR(120);
CREATE INDEX IF NOT EXISTS idx_ai_usage_campaign ON ai_usage_events (campaign_id, created_at DESC);
