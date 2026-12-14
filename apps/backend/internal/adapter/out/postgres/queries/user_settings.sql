-- name: GetUserSettingsByUserID :one
SELECT
    id,
    user_id,
    skills,
    grade,
    employment_types,
    location,
    updated_at
FROM user_settings
WHERE user_id = $1;

-- name: UpsertUserSettings :one
INSERT INTO user_settings (
    user_id,
    skills,
    grade,
    employment_types,
    location,
    updated_at
) VALUES (
    $1, $2, $3, $4, $5, $6
)
ON CONFLICT (user_id) DO UPDATE SET
    skills           = EXCLUDED.skills,
    grade            = EXCLUDED.grade,
    employment_types = EXCLUDED.employment_types,
    location         = EXCLUDED.location,
    updated_at       = EXCLUDED.updated_at
RETURNING
    id,
    user_id,
    skills,
    grade,
    employment_types,
    location,
    updated_at;
