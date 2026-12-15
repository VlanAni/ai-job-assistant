package mapper

import (
	"testing"
	"time"

	"ai-job-assistant/backend/internal/adapter/out/postgres/sqlc"
	"ai-job-assistant/backend/internal/domain/model"
	pkgutils "ai-job-assistant/backend/pkg/utils"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"
	"github.com/stretchr/testify/assert"
)

func TestToDomainUserVacancy(t *testing.T) {
	id := uuid.New()
	userID := uuid.New()
	vacancyID := uuid.New()
	now := time.Now().UTC()

	raw := sqlc.UserVacancy{
		ID:          id,
		UserID:      userID,
		VacancyID:   vacancyID,
		MatchScore:  pgtype.Int4{Int32: 85, Valid: true},
		AiSummary:   pgtype.Text{String: "good match", Valid: true},
		CoverLetter: pgtype.Text{String: "letter", Valid: true},
		IsSeen:      pgtype.Bool{Bool: true, Valid: true},
		CreatedAt:   pgtype.Timestamptz{Time: now, Valid: true},
		UpdatedAt:   pgtype.Timestamptz{Time: now, Valid: true},
	}

	uv := ToDomainUserVacancy(raw)

	assert.Equal(t, id, uv.ID())
	assert.Equal(t, userID, uv.UserID())
	assert.Equal(t, vacancyID, uv.VacancyID())
	assert.Equal(t, 85, *uv.MatchScore())
	assert.Equal(t, "good match", *uv.AISummary())
	assert.Equal(t, "letter", *uv.CoverLetter())
	assert.Equal(t, true, *uv.IsSeen())
	assert.Nil(t, uv.IsFavorite())
}

func TestToSQLCSaveMatchResults(t *testing.T) {
	uv, err := model.NewUserVacancy(
		uuid.New(), uuid.New(),
		pkgutils.VPtr(85), pkgutils.VPtr("good match"),
	)
	assert.NoError(t, err)

	params := ToSQLCSaveMatchResults([]*model.UserVacancy{uv})

	assert.Len(t, params, 1)
	assert.Equal(t, uv.ID(), params[0].ID)
	assert.Equal(t, uv.UserID(), params[0].UserID)
	assert.Equal(t, uv.VacancyID(), params[0].VacancyID)
	assert.Equal(t, int32(85), params[0].MatchScore.Int32)
	assert.True(t, params[0].MatchScore.Valid)
	assert.Equal(t, "good match", params[0].AiSummary.String)
}

func TestToDomainMatchingTask(t *testing.T) {
	userID := uuid.New()
	vacancyID := uuid.New()

	raw := sqlc.ListPendingMatchingTasksRow{
		UserID:                  userID,
		VacancyID:               vacancyID,
		SettingsID:              1,
		Skills:                  []byte(`["Go"]`),
		SettingsGrade:           sqlc.NullGrade{Grade: sqlc.Grade("MIDDLE"), Valid: true},
		SettingsEmploymentTypes: []sqlc.EmploymentType{"REMOTE"},
		CvPath:                  pgtype.Text{String: "/storage/cvs/1.pdf", Valid: true},
		ExternalID:              "ext-1",
		Source:                  "hh",
		Title:                   "Go Developer",
		Grade:                   sqlc.Grade("MIDDLE"),
		EmploymentTypes:         []sqlc.EmploymentType{"REMOTE"},
		Description:             "desc",
		Url:                     "https://example.com",
		PublishedAt:             time.Now().UTC(),
		ParsedAt:                time.Now().UTC(),
	}

	task, err := ToDomainMatchingTask(raw)

	assert.NoError(t, err)
	assert.Equal(t, userID, task.UserID)
	assert.Equal(t, vacancyID, task.VacancyID)
	assert.Equal(t, []string{"Go"}, task.Settings.Skills())
	assert.Equal(t, model.GradeMiddle, *task.Settings.Grade())
	assert.Equal(t, "/storage/cvs/1.pdf", *task.CVPath)
	assert.Equal(t, vacancyID, task.Vacancy.ID())
	assert.Equal(t, "Go Developer", task.Vacancy.Title())
}
