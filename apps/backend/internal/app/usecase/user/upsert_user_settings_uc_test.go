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

func TestUpsertUserSettingsUC_Execute(t *testing.T) {
	now := time.Now().UTC()
	userID := uuid.New()
	dbErr := errors.New("db error")

	existingUser := model.RestoreUser(
		userID,
		123456789,
		pkgutils.VPtr("johndoe"),
		pkgutils.VPtr("John"),
		nil,
		model.LanguageEnglish,
		nil,
		now.Add(-2*time.Hour),
		now.Add(-1*time.Hour),
	)

	gradeSenior := model.GradeSenior
	savedSettings := model.RestoreUserSettings(
		42,
		userID,
		[]string{"Go", "PostgreSQL"},
		&gradeSenior,
		[]model.EmploymentType{model.EmploymentRemote, model.EmploymentHybrid},
		pkgutils.VPtr("Remote"),
		now,
	)

	savedMinimalSettings := model.RestoreUserSettings(
		43,
		userID,
		[]string{},
		nil,
		nil,
		nil,
		now,
	)

	tests := []struct {
		name        string
		input       dto.UpsertUserSettingsInput
		mockSetup   func(u *mocks.MockUserRepository, s *mocks.MockUserSettingsRepository)
		want        *dto.UpsertUserSettingsOutput
		wantErr     bool
		expectedErr error
	}{
		{
			name: "successful upsert with all fields",
			input: dto.UpsertUserSettingsInput{
				UserID:          userID,
				Skills:          []string{"Go", "PostgreSQL"},
				Grade:           pkgutils.VPtr("SENIOR"),
				EmploymentTypes: []string{"REMOTE", "hybrid"},
				Location:        pkgutils.VPtr("Remote"),
			},
			mockSetup: func(u *mocks.MockUserRepository, s *mocks.MockUserSettingsRepository) {
				u.EXPECT().GetByID(mock.Anything, userID).Return(existingUser, nil).Once()
				s.EXPECT().Save(mock.Anything, mock.MatchedBy(func(st *model.UserSettings) bool {
					return st.UserID() == userID &&
						len(st.Skills()) == 2 &&
						st.Grade() != nil && *st.Grade() == model.GradeSenior &&
						len(st.EmploymentTypes()) == 2 &&
						st.EmploymentTypes()[0] == model.EmploymentRemote &&
						st.EmploymentTypes()[1] == model.EmploymentHybrid &&
						st.Location() != nil && *st.Location() == "Remote"
				})).Return(savedSettings, nil).Once()
			},
			want: &dto.UpsertUserSettingsOutput{
				ID:              42,
				UserID:          userID,
				Skills:          []string{"Go", "PostgreSQL"},
				Grade:           pkgutils.VPtr("senior"),
				EmploymentTypes: []string{"remote", "hybrid"},
				Location:        pkgutils.VPtr("Remote"),
				UpdatedAt:       now,
			},
		},
		{
			name: "successful upsert with minimal nullable fields",
			input: dto.UpsertUserSettingsInput{
				UserID: userID,
			},
			mockSetup: func(u *mocks.MockUserRepository, s *mocks.MockUserSettingsRepository) {
				u.EXPECT().GetByID(mock.Anything, userID).Return(existingUser, nil).Once()
				s.EXPECT().Save(mock.Anything, mock.MatchedBy(func(st *model.UserSettings) bool {
					return st.UserID() == userID &&
						st.Skills() != nil && len(st.Skills()) == 0 &&
						st.Grade() == nil &&
						st.EmploymentTypes() == nil &&
						st.Location() == nil
				})).Return(savedMinimalSettings, nil).Once()
			},
			want: &dto.UpsertUserSettingsOutput{
				ID:        43,
				UserID:    userID,
				Skills:    []string{},
				UpdatedAt: now,
			},
		},
		{
			name:        "empty user_id returns ErrInvalidInput without calling repos",
			input:       dto.UpsertUserSettingsInput{UserID: uuid.Nil},
			mockSetup:   func(u *mocks.MockUserRepository, s *mocks.MockUserSettingsRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "invalid grade returns ErrInvalidInput without calling repos",
			input: dto.UpsertUserSettingsInput{
				UserID: userID,
				Grade:  pkgutils.VPtr("principal"),
			},
			mockSetup:   func(u *mocks.MockUserRepository, s *mocks.MockUserSettingsRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "invalid employment_type returns ErrInvalidInput without calling repos",
			input: dto.UpsertUserSettingsInput{
				UserID:          userID,
				EmploymentTypes: []string{"freelance"},
			},
			mockSetup:   func(u *mocks.MockUserRepository, s *mocks.MockUserSettingsRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "empty location string returns ErrInvalidInput without calling repos",
			input: dto.UpsertUserSettingsInput{
				UserID:   userID,
				Location: pkgutils.VPtr(""),
			},
			mockSetup:   func(u *mocks.MockUserRepository, s *mocks.MockUserSettingsRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "user not found returns ErrUserNotFound",
			input: dto.UpsertUserSettingsInput{
				UserID: userID,
			},
			mockSetup: func(u *mocks.MockUserRepository, s *mocks.MockUserSettingsRepository) {
				u.EXPECT().GetByID(mock.Anything, userID).Return(nil, pkgerrs.ErrObjectNotFound).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUserNotFound,
		},
		{
			name: "get user db error returns ErrGetUserDB",
			input: dto.UpsertUserSettingsInput{
				UserID: userID,
			},
			mockSetup: func(u *mocks.MockUserRepository, s *mocks.MockUserSettingsRepository) {
				u.EXPECT().GetByID(mock.Anything, userID).Return(nil, dbErr).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrGetUserDB,
		},
		{
			name: "save settings db error returns ErrUpsertUserSettingsDB",
			input: dto.UpsertUserSettingsInput{
				UserID: userID,
			},
			mockSetup: func(u *mocks.MockUserRepository, s *mocks.MockUserSettingsRepository) {
				u.EXPECT().GetByID(mock.Anything, userID).Return(existingUser, nil).Once()
				s.EXPECT().Save(mock.Anything, mock.Anything).Return(nil, dbErr).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUpsertUserSettingsDB,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			userRepo := mocks.NewMockUserRepository(t)
			settingsRepo := mocks.NewMockUserSettingsRepository(t)
			tt.mockSetup(userRepo, settingsRepo)

			uc := NewUpsertUserSettingsUC(userRepo, settingsRepo)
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
