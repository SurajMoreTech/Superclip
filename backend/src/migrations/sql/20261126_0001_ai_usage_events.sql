CREATE TABLE IF NOT EXISTS ai_usage_events (
    id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    task_type VARCHAR(40) NOT NULL,
    provider VARCHAR(30) NOT NULL,
    model VARCHAR(120) NOT NULL,
    status VARCHAR(10) NOT NULL,
    http_status INTEGER,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    attempt INTEGER NOT NULL DEFAULT 1,
    is_fallback BOOLEAN NOT NULL DEFAULT FALSE,
    error_type VARCHAR(120),
    task_id UUID
);

CREATE INDEX IF NOT EXISTS idx_ai_usage_created_at ON ai_usage_events (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ai_usage_task_id ON ai_usage_events (task_id);
CREATE INDEX IF NOT EXISTS idx_ai_usage_task_type ON ai_usage_events (task_type);
