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

func TestToDomainUserByIDRow(t *testing.T) {
	userID := uuid.New()
	cvID := uuid.New()
	now := time.Now().UTC()

	tests := []struct {
		name    string
		row     sqlc.GetUserByIDRow
		wantCV  bool
		wantNil bool
	}{
		{
			name: "user with cv",
			row: sqlc.GetUserByIDRow{
				ID:         userID,
				TelegramID: 123456789,
				Username:   pgtype.Text{String: "johndoe", Valid: true},
				Language:   sqlc.InterfaceLangEN,
				CreatedAt:  pgtype.Timestamptz{Time: now, Valid: true},
				UpdatedAt:  pgtype.Timestamptz{Time: now, Valid: true},
				CvID:       pgtype.UUID{Bytes: cvID, Valid: true},
				CvFileID:   pgtype.Text{String: "file_1", Valid: true},
				CvPath:     pgtype.Text{String: "/storage/cvs/1.pdf", Valid: true},
			},
			wantCV: true,
		},
		{
			name: "user without cv",
			row: sqlc.GetUserByIDRow{
				ID:         userID,
				TelegramID: 123456789,
				Language:   sqlc.InterfaceLangEN,
				CreatedAt:  pgtype.Timestamptz{Time: now, Valid: true},
				UpdatedAt:  pgtype.Timestamptz{Time: now, Valid: true},
			},
			wantCV: false,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			user := ToDomainUserByIDRow(tt.row)

			assert.Equal(t, userID, user.ID())
			assert.Equal(t, int64(123456789), user.TelegramID())
			assert.Equal(t, model.InterfaceLang(sqlc.InterfaceLangEN), user.Language())

			if tt.wantCV {
				assert.NotNil(t, user.CV())
				assert.Equal(t, cvID, user.CV().ID())
				assert.Equal(t, userID, user.CV().UserID())
				assert.Equal(t, "file_1", user.CV().FileID())
				assert.Equal(t, "/storage/cvs/1.pdf", user.CV().Path())
			} else {
				assert.Nil(t, user.CV())
			}
		})
	}
}

func TestUserSettingsMapper_RoundTrip(t *testing.T) {
	userID := uuid.New()
	grade := model.GradeJunior

	settings, err := model.NewUserSettings(
		userID,
		[]string{"Go", "PostgreSQL"},
		&grade,
		[]model.EmploymentType{model.EmploymentRemote, model.EmploymentHybrid},
		pkgutils.VPtr("Moscow"),
	)
	assert.NoError(t, err)

	params, err := ToSQLCUpsertUserSettings(settings)
	assert.NoError(t, err)
	assert.Equal(t, userID, params.UserID)
	assert.JSONEq(t, `["Go","PostgreSQL"]`, string(params.Skills))
	assert.Equal(t, sqlc.Grade("JUNIOR"), params.Grade.Grade)
	assert.True(t, params.Grade.Valid)
	assert.Equal(t, []sqlc.EmploymentType{"REMOTE", "HYBRID"}, params.EmploymentTypes)

	restored, err := ToDomainUserSettings(sqlc.UserSetting{
		ID:              1,
		UserID:          params.UserID,
		Skills:          params.Skills,
		Grade:           params.Grade,
		EmploymentTypes: params.EmploymentTypes,
		Location:        params.Location,
		UpdatedAt:       params.UpdatedAt,
	})
	assert.NoError(t, err)
	assert.Equal(t, settings.Skills(), restored.Skills())
	assert.Equal(t, settings.Grade(), restored.Grade())
	assert.Equal(t, settings.EmploymentTypes(), restored.EmploymentTypes())
	assert.Equal(t, settings.Location(), restored.Location())
}
