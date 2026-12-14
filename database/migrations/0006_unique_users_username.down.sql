DROP INDEX IF EXISTS idx_users_username_unique;

CREATE INDEX IF NOT EXISTS idx_users_username ON users(username) WHERE username IS NOT NULL;
