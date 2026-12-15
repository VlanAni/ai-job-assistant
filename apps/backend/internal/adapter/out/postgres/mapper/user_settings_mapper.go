package mapper

import (
	"encoding/json"
	"strings"

	"ai-job-assistant/backend/internal/adapter/out/postgres/sqlc"
	"ai-job-assistant/backend/internal/domain/model"

	"github.com/jackc/pgx/v5/pgtype"
)

func ToSQLCUpsertUserSettings(settings *model.UserSettings) (sqlc.UpsertUserSettingsParams, error) {
	if settings == nil {
		return sqlc.UpsertUserSettingsParams{}, nil
	}

	skills := settings.Skills()
	if skills == nil {
		skills = []string{}
	}

	rawSkills, err := json.Marshal(skills)
	if err != nil {
		return sqlc.UpsertUserSettingsParams{}, err
	}

	params := sqlc.UpsertUserSettingsParams{
		UserID:          settings.UserID(),
		Skills:          rawSkills,
		EmploymentTypes: toSQLCEmploymentTypes(settings.EmploymentTypes()),
		UpdatedAt:       pgtype.Timestamptz{Time: settings.UpdatedAt(), Valid: true},
	}

	if settings.Grade() != nil {
		params.Grade = sqlc.NullGrade{
			Grade: sqlc.Grade(strings.ToUpper(settings.Grade().String())),
			Valid: true,
		}
	}
	if settings.Location() != nil {
		params.Location = pgtype.Text{String: *settings.Location(), Valid: true}
	}

	return params, nil
}

func ToDomainUserSettings(raw sqlc.UserSetting) (*model.UserSettings, error) {
	var skills []string
	if len(raw.Skills) > 0 {
		if err := json.Unmarshal(raw.Skills, &skills); err != nil {
			return nil, err
		}
	}

	var grade *model.Grade
	if raw.Grade.Valid {
		g := model.Grade(strings.ToLower(string(raw.Grade.Grade)))
		grade = &g
	}

	return model.RestoreUserSettings(
		raw.ID,
		raw.UserID,
		skills,
		grade,
		toDomainEmploymentTypes(raw.EmploymentTypes),
		textPtr(raw.Location),
		raw.UpdatedAt.Time,
	), nil
}

func toSQLCEmploymentTypes(eTypes []model.EmploymentType) []sqlc.EmploymentType {
	if eTypes == nil {
		return nil
	}

	result := make([]sqlc.EmploymentType, 0, len(eTypes))
	for _, eType := range eTypes {
		result = append(result, sqlc.EmploymentType(strings.ToUpper(eType.String())))
	}

	return result
}

func toDomainEmploymentTypes(rawList []sqlc.EmploymentType) []model.EmploymentType {
	if rawList == nil {
		return nil
	}

	result := make([]model.EmploymentType, 0, len(rawList))
	for _, rawEType := range rawList {
		result = append(result, model.EmploymentType(strings.ToLower(string(rawEType))))
	}

	return result
}
