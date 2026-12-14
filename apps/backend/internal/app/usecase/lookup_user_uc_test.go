package usecase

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

func TestLookupUserUC_Execute(t *testing.T) {
	now := time.Now().UTC()
	createdAt := now.Add(-2 * time.Hour)
	updatedAt := now.Add(-1 * time.Hour)

	userID := uuid.New()
	user := model.RestoreUser(
		userID,
		123456789,
		pkgutils.VPtr("johndoe"),
		pkgutils.VPtr("John"),
		pkgutils.VPtr("Doe"),
		model.LanguageRussian,
		nil,
		createdAt,
		updatedAt,
	)

	dbErr := errors.New("db query failed")

	tests := []struct {
		name        string
		input       dto.LookupUserInput
		mockSetup   func(m *mocks.MockUserRepository)
		want        *dto.LookupUserOutput
		wantErr     bool
		expectedErr error
	}{
		{
			name:  "successful lookup by telegram_id",
			input: dto.LookupUserInput{TelegramID: pkgutils.VPtr(int64(123456789))},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(user, nil).Once()
			},
			want: &dto.LookupUserOutput{
				ID:         userID,
				TelegramID: 123456789,
				Username:   pkgutils.VPtr("johndoe"),
				FirstName:  pkgutils.VPtr("John"),
				LastName:   pkgutils.VPtr("Doe"),
				Language:   model.LanguageRussian,
				CreatedAt:  createdAt,
				UpdatedAt:  updatedAt,
			},
		},
		{
			name:  "successful lookup by username",
			input: dto.LookupUserInput{Username: pkgutils.VPtr("johndoe")},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByUsername(mock.Anything, "johndoe").Return(user, nil).Once()
			},
			want: &dto.LookupUserOutput{
				ID:         userID,
				TelegramID: 123456789,
				Username:   pkgutils.VPtr("johndoe"),
				FirstName:  pkgutils.VPtr("John"),
				LastName:   pkgutils.VPtr("Doe"),
				Language:   model.LanguageRussian,
				CreatedAt:  createdAt,
				UpdatedAt:  updatedAt,
			},
		},
		{
			name:        "both nil returns ErrInvalidInput without calling repo",
			input:       dto.LookupUserInput{},
			mockSetup:   func(m *mocks.MockUserRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "both provided returns ErrInvalidInput without calling repo",
			input: dto.LookupUserInput{
				TelegramID: pkgutils.VPtr(int64(123456789)),
				Username:   pkgutils.VPtr("johndoe"),
			},
			mockSetup:   func(m *mocks.MockUserRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:        "non-positive telegram_id returns ErrInvalidInput without calling repo",
			input:       dto.LookupUserInput{TelegramID: pkgutils.VPtr(int64(0))},
			mockSetup:   func(m *mocks.MockUserRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:        "empty username returns ErrInvalidInput without calling repo",
			input:       dto.LookupUserInput{Username: pkgutils.VPtr("")},
			mockSetup:   func(m *mocks.MockUserRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:  "not found by telegram_id returns ErrUserNotFound",
			input: dto.LookupUserInput{TelegramID: pkgutils.VPtr(int64(999))},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByTelegramID(mock.Anything, int64(999)).Return(nil, pkgerrs.ErrObjectNotFound).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUserNotFound,
		},
		{
			name:  "not found by username returns ErrUserNotFound",
			input: dto.LookupUserInput{Username: pkgutils.VPtr("unknown")},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByUsername(mock.Anything, "unknown").Return(nil, pkgerrs.ErrObjectNotFound).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUserNotFound,
		},
		{
			name:  "db error returns ErrGetUserDB",
			input: dto.LookupUserInput{Username: pkgutils.VPtr("johndoe")},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByUsername(mock.Anything, "johndoe").Return(nil, dbErr).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrGetUserDB,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			repo := mocks.NewMockUserRepository(t)
			tt.mockSetup(repo)

			uc := NewLookupUserUC(repo)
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
