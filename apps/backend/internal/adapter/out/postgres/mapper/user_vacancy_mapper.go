package mapper

import (
	"ai-job-assistant/backend/internal/adapter/out/postgres/sqlc"
	"ai-job-assistant/backend/internal/domain/model"
	"ai-job-assistant/backend/internal/domain/port"

	"github.com/jackc/pgx/v5/pgtype"
)

func ToDomainUserVacancy(raw sqlc.UserVacancy) *model.UserVacancy {
	return model.RestoreUserVacancy(
		raw.ID, raw.UserID, raw.VacancyID,
		intPtr(raw.MatchScore),
		textPtr(raw.AiSummary), textPtr(raw.CoverLetter),
		boolPtr(raw.IsSeen), boolPtr(raw.IsFavorite),
		raw.CreatedAt.Time, raw.UpdatedAt.Time,
	)
}

func ToSQLCSaveMatchResults(results []*model.UserVacancy) []sqlc.SaveMatchResultsParams {
	if results == nil {
		return nil
	}

	params := make([]sqlc.SaveMatchResultsParams, 0, len(results))
	for _, result := range results {
		p := sqlc.SaveMatchResultsParams{
			ID:        result.ID(),
			UserID:    result.UserID(),
			VacancyID: result.VacancyID(),
			CreatedAt: pgtype.Timestamptz{Time: result.CreatedAt(), Valid: true},
			UpdatedAt: pgtype.Timestamptz{Time: result.UpdatedAt(), Valid: true},
		}
		if result.MatchScore() != nil {
			p.MatchScore = pgtype.Int4{Int32: int32(*result.MatchScore()), Valid: true}
		}
		if result.AISummary() != nil {
			p.AiSummary = pgtype.Text{String: *result.AISummary(), Valid: true}
		}
		params = append(params, p)
	}

	return params
}

func ToDomainRecommendationFromListRow(raw sqlc.ListUserRecommendationsRow) *port.Recommendation {
	return restoreRecommendation(
		sqlc.UserVacancy{
			ID:          raw.ID,
			UserID:      raw.UserID,
			VacancyID:   raw.VacancyID,
			MatchScore:  raw.MatchScore,
			AiSummary:   raw.AiSummary,
			CoverLetter: raw.CoverLetter,
			IsSeen:      raw.IsSeen,
			IsFavorite:  raw.IsFavorite,
			CreatedAt:   raw.CreatedAt,
			UpdatedAt:   raw.UpdatedAt,
		},
		sqlc.Vacancy{
			ID:              raw.VacancyID,
			ExternalID:      raw.ExternalID,
			Source:          raw.Source,
			Title:           raw.Title,
			Company:         raw.Company,
			SalaryText:      raw.SalaryText,
			SalaryFrom:      raw.SalaryFrom,
			SalaryTo:        raw.SalaryTo,
			Currency:        raw.Currency,
			Grade:           raw.Grade,
			EmploymentTypes: raw.EmploymentTypes,
			LocationText:    raw.LocationText,
			Country:         raw.Country,
			City:            raw.City,
			Description:     raw.Description,
			Url:             raw.Url,
			PublishedAt:     raw.PublishedAt,
			ParsedAt:        raw.ParsedAt,
		},
	)
}

func ToDomainRecommendationFromGetRow(raw sqlc.GetUserRecommendationRow) *port.Recommendation {
	return restoreRecommendation(
		sqlc.UserVacancy{
			ID:          raw.ID,
			UserID:      raw.UserID,
			VacancyID:   raw.VacancyID,
			MatchScore:  raw.MatchScore,
			AiSummary:   raw.AiSummary,
			CoverLetter: raw.CoverLetter,
			IsSeen:      raw.IsSeen,
			IsFavorite:  raw.IsFavorite,
			CreatedAt:   raw.CreatedAt,
			UpdatedAt:   raw.UpdatedAt,
		},
		sqlc.Vacancy{
			ID:              raw.VacancyID,
			ExternalID:      raw.ExternalID,
			Source:          raw.Source,
			Title:           raw.Title,
			Company:         raw.Company,
			SalaryText:      raw.SalaryText,
			SalaryFrom:      raw.SalaryFrom,
			SalaryTo:        raw.SalaryTo,
			Currency:        raw.Currency,
			Grade:           raw.Grade,
			EmploymentTypes: raw.EmploymentTypes,
			LocationText:    raw.LocationText,
			Country:         raw.Country,
			City:            raw.City,
			Description:     raw.Description,
			Url:             raw.Url,
			PublishedAt:     raw.PublishedAt,
			ParsedAt:        raw.ParsedAt,
		},
	)
}

func ToDomainMatchingTask(raw sqlc.ListPendingMatchingTasksRow) (*port.MatchingTask, error) {
	settings, err := ToDomainUserSettings(sqlc.UserSetting{
		ID:              raw.SettingsID,
		UserID:          raw.UserID,
		Skills:          raw.Skills,
		Grade:           raw.SettingsGrade,
		EmploymentTypes: raw.SettingsEmploymentTypes,
		Location:        raw.SettingsLocation,
		UpdatedAt:       raw.SettingsUpdatedAt,
	})
	if err != nil {
		return nil, err
	}

	return &port.MatchingTask{
		UserID:    raw.UserID,
		VacancyID: raw.VacancyID,
		Settings:  settings,
		CVPath:    textPtr(raw.CvPath),
		Vacancy: ToDomainVacancy(sqlc.Vacancy{
			ID:              raw.VacancyID,
			ExternalID:      raw.ExternalID,
			Source:          raw.Source,
			Title:           raw.Title,
			Company:         raw.Company,
			SalaryText:      raw.SalaryText,
			SalaryFrom:      raw.SalaryFrom,
			SalaryTo:        raw.SalaryTo,
			Currency:        raw.Currency,
			Grade:           raw.Grade,
			EmploymentTypes: raw.EmploymentTypes,
			LocationText:    raw.LocationText,
			Country:         raw.Country,
			City:            raw.City,
			Description:     raw.Description,
			Url:             raw.Url,
			PublishedAt:     raw.PublishedAt,
			ParsedAt:        raw.ParsedAt,
		}),
	}, nil
}

func restoreRecommendation(userVacancy sqlc.UserVacancy, vacancy sqlc.Vacancy) *port.Recommendation {
	return &port.Recommendation{
		UserVacancy: ToDomainUserVacancy(userVacancy),
		Vacancy:     ToDomainVacancy(vacancy),
	}
}

func intPtr(v pgtype.Int4) *int {
	if !v.Valid {
		return nil
	}
	i := int(v.Int32)
	return &i
}

func boolPtr(v pgtype.Bool) *bool {
	if !v.Valid {
		return nil
	}
	return &v.Bool
}
