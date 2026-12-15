package user

import (
	"context"
	"errors"
	"testing"
	"time"

	"ai-job-assistant/backend/internal/app/dto"
	ucerrs "ai-job-assistant/backend/internal/app/errs"
	"ai-job-assistant/backend/internal/domain/model"
	"ai-job-assistant/backend/internal/domain/port/mocks"
	pkgerrs "ai-job-assistant/backend/pkg/errs"
	pkgutils "ai-job-assistant/backend/pkg/utils"

	"github.com/google/uuid"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/mock"
)

func TestGetUserSettingsUC_Execute(t *testing.T) {
	updatedAt := time.Now().UTC().Add(-1 * time.Hour)
	userID := uuid.New()
	grade := model.GradeSenior
	settings := model.RestoreUserSettings(
		1,
		userID,
		[]string{"Go", "PostgreSQL"},
		&grade,
		[]model.EmploymentType{model.EmploymentRemote, model.EmploymentHybrid},
		pkgutils.VPtr("Remote"),
		updatedAt,
	)

	dbErr := errors.New("db query failed")

	tests := []struct {
		name        string
		input       dto.GetUserSettingsInput
		mockSetup   func(m *mocks.MockUserSettingsRepository)
		want        *dto.GetUserSettingsOutput
		wantErr     bool
		expectedErr error
	}{
		{
			name:  "successful retrieval of user settings",
			input: dto.GetUserSettingsInput{UserID: userID},
			mockSetup: func(m *mocks.MockUserSettingsRepository) {
				m.EXPECT().GetByUserID(mock.Anything, userID).Return(settings, nil).Once()
			},
			want: &dto.GetUserSettingsOutput{
				ID:              1,
				UserID:          userID,
				Skills:          []string{"Go", "PostgreSQL"},
				Grade:           pkgutils.VPtr("senior"),
				EmploymentTypes: []string{"remote", "hybrid"},
				Location:        pkgutils.VPtr("Remote"),
				UpdatedAt:       updatedAt,
			},
		},
		{
			name:        "empty user_id returns ErrInvalidInput without calling repo",
			input:       dto.GetUserSettingsInput{UserID: uuid.Nil},
			mockSetup:   func(m *mocks.MockUserSettingsRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:  "settings not found returns ErrUserSettingsNotFound",
			input: dto.GetUserSettingsInput{UserID: userID},
			mockSetup: func(m *mocks.MockUserSettingsRepository) {
				m.EXPECT().GetByUserID(mock.Anything, userID).Return(nil, pkgerrs.ErrObjectNotFound).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUserSettingsNotFound,
		},
		{
			name:  "db error returns ErrGetUserSettingsDB",
			input: dto.GetUserSettingsInput{UserID: userID},
			mockSetup: func(m *mocks.MockUserSettingsRepository) {
				m.EXPECT().GetByUserID(mock.Anything, userID).Return(nil, dbErr).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrGetUserSettingsDB,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			repo := mocks.NewMockUserSettingsRepository(t)
			tt.mockSetup(repo)

			uc := NewGetUserSettingsUC(repo)
			out, err := uc.Execute(context.Background(), tt.input)

			if tt.wantErr {
				assert.Error(t, err)
				assert.Nil(t, out)
				assert.True(t, errors.Is(err, tt.expectedErr))
			} else {
				assert.NoError(t, err)
				assert.Equal(t, tt.want, out)
			}
		})
	}
}
