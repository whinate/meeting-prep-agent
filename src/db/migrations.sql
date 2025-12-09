-- Meeting Prep Agent Database Schema
-- Run this in your Supabase SQL editor

-- Processed meetings (prevent duplicates)
CREATE TABLE IF NOT EXISTS processed_meetings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    meeting_id TEXT UNIQUE NOT NULL,
    meeting_title TEXT,
    meeting_time TIMESTAMPTZ,
    processed_at TIMESTAMPTZ DEFAULT NOW(),
    dossier_sent BOOLEAN DEFAULT FALSE,
    dossier_content JSONB,
    error TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Person research cache
CREATE TABLE IF NOT EXISTS person_cache (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT UNIQUE NOT NULL,
    name TEXT,
    research_data JSONB NOT NULL,
    researched_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ DEFAULT (NOW() + INTERVAL '7 days'),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Company research cache
CREATE TABLE IF NOT EXISTS company_cache (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    domain TEXT UNIQUE NOT NULL,
    name TEXT,
    research_data JSONB NOT NULL,
    researched_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ DEFAULT (NOW() + INTERVAL '1 day'),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- User settings
CREATE TABLE IF NOT EXISTS user_settings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_email TEXT UNIQUE NOT NULL,
    settings JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_processed_meetings_meeting_id ON processed_meetings(meeting_id);
CREATE INDEX IF NOT EXISTS idx_processed_meetings_time ON processed_meetings(meeting_time);
CREATE INDEX IF NOT EXISTS idx_person_cache_email ON person_cache(email);
CREATE INDEX IF NOT EXISTS idx_person_cache_expires ON person_cache(expires_at);
CREATE INDEX IF NOT EXISTS idx_company_cache_domain ON company_cache(domain);
CREATE INDEX IF NOT EXISTS idx_company_cache_expires ON company_cache(expires_at);
CREATE INDEX IF NOT EXISTS idx_user_settings_email ON user_settings(user_email);

-- Function to auto-update updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger for user_settings
DROP TRIGGER IF EXISTS update_user_settings_updated_at ON user_settings;
CREATE TRIGGER update_user_settings_updated_at
    BEFORE UPDATE ON user_settings
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Clean up expired cache entries (run periodically)
-- You can set this up as a Supabase cron job or call it manually
CREATE OR REPLACE FUNCTION cleanup_expired_cache()
RETURNS void AS $$
BEGIN
    DELETE FROM person_cache WHERE expires_at < NOW();
    DELETE FROM company_cache WHERE expires_at < NOW();
END;
$$ LANGUAGE plpgsql;
