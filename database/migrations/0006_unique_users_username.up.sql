DROP INDEX IF EXISTS idx_users_username;

CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_unique
    ON users (LOWER(username))
    WHERE username IS NOT NULL;
