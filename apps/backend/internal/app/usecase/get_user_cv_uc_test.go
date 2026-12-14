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

	"github.com/google/uuid"
	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/mock"
)

func TestGetUserCVUC_Execute(t *testing.T) {
	now := time.Now().UTC()
	createdAt := now.Add(-2 * time.Hour)
	updatedAt := now.Add(-1 * time.Hour)

	cvID := uuid.New()
	userID := uuid.New()
	cv := model.RestoreCV(
		cvID,
		userID,
		"tg_file_123",
		"/storage/cvs/resume.pdf",
		createdAt,
		updatedAt,
	)

	dbErr := errors.New("db query failed")

	tests := []struct {
		name        string
		input       dto.GetUserCVInput
		mockSetup   func(m *mocks.MockUserRepository)
		want        *dto.GetUserCVOutput
		wantErr     bool
		expectedErr error
	}{
		{
			name:  "successful retrieval of cv",
			input: dto.GetUserCVInput{UserID: userID},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetCV(mock.Anything, userID).Return(cv, nil).Once()
			},
			want: &dto.GetUserCVOutput{
				ID:        cvID,
				UserID:    userID,
				FileID:    "tg_file_123",
				Path:      "/storage/cvs/resume.pdf",
				CreatedAt: createdAt,
				UpdatedAt: updatedAt,
			},
		},
		{
			name:        "empty user_id returns ErrInvalidInput without calling repo",
			input:       dto.GetUserCVInput{UserID: uuid.Nil},
			mockSetup:   func(m *mocks.MockUserRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:  "cv not found returns ErrCVNotFound",
			input: dto.GetUserCVInput{UserID: userID},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetCV(mock.Anything, userID).Return(nil, pkgerrs.ErrObjectNotFound).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrCVNotFound,
		},
		{
			name:  "db error returns ErrGetCVDB",
			input: dto.GetUserCVInput{UserID: userID},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetCV(mock.Anything, userID).Return(nil, dbErr).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrGetCVDB,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			repo := mocks.NewMockUserRepository(t)
			tt.mockSetup(repo)

			uc := NewGetUserCVUC(repo)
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
