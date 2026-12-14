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

func TestGetUserUC_Execute(t *testing.T) {
	now := time.Now().UTC()
	createdAt := now.Add(-2 * time.Hour)
	updatedAt := now.Add(-1 * time.Hour)

	fullID := uuid.New()
	fullUser := model.RestoreUser(
		fullID,
		123456789,
		pkgutils.VPtr("johndoe"),
		pkgutils.VPtr("John"),
		pkgutils.VPtr("Doe"),
		model.LanguageRussian,
		nil,
		createdAt,
		updatedAt,
	)

	minID := uuid.New()
	minUser := model.RestoreUser(
		minID,
		987654321,
		nil,
		pkgutils.VPtr("Alice"),
		nil,
		model.LanguageEnglish,
		nil,
		createdAt,
		updatedAt,
	)

	notFoundID := uuid.New()
	dbErrID := uuid.New()
	dbErr := errors.New("db query failed")

	tests := []struct {
		name        string
		input       dto.GetUserInput
		mockSetup   func(m *mocks.MockUserRepository)
		want        *dto.GetUserOutput
		wantErr     bool
		expectedErr error
	}{
		{
			name:  "successful retrieval of full user",
			input: dto.GetUserInput{ID: fullID},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, fullID).Return(fullUser, nil).Once()
			},
			want: &dto.GetUserOutput{
				ID:         fullID,
				TelegramID: 123456789,
				Username:   pkgutils.VPtr("johndoe"),
				FirstName:  pkgutils.VPtr("John"),
				LastName:   pkgutils.VPtr("Doe"),
				Language:   model.LanguageRussian,
				CreatedAt:  createdAt,
				UpdatedAt:  updatedAt,
			},
			wantErr:     false,
			expectedErr: nil,
		},
		{
			name:  "successful retrieval of minimal user",
			input: dto.GetUserInput{ID: minID},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, minID).Return(minUser, nil).Once()
			},
			want: &dto.GetUserOutput{
				ID:         minID,
				TelegramID: 987654321,
				Username:   nil,
				FirstName:  pkgutils.VPtr("Alice"),
				LastName:   nil,
				Language:   model.LanguageEnglish,
				CreatedAt:  createdAt,
				UpdatedAt:  updatedAt,
			},
			wantErr:     false,
			expectedErr: nil,
		},
		{
			name:        "empty id returns ErrInvalidInput without calling repo",
			input:       dto.GetUserInput{ID: uuid.Nil},
			mockSetup:   func(m *mocks.MockUserRepository) {},
			want:        nil,
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:  "user not found returns ErrUserNotFound",
			input: dto.GetUserInput{ID: notFoundID},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, notFoundID).Return(nil, pkgerrs.ErrObjectNotFound).Once()
			},
			want:        nil,
			wantErr:     true,
			expectedErr: ucerrs.ErrUserNotFound,
		},
		{
			name:  "database error returns ErrGetUserDB",
			input: dto.GetUserInput{ID: dbErrID},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, dbErrID).Return(nil, dbErr).Once()
			},
			want:        nil,
			wantErr:     true,
			expectedErr: ucerrs.ErrGetUserDB,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			repo := mocks.NewMockUserRepository(t)
			tt.mockSetup(repo)

			uc := NewGetUserUC(repo)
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
