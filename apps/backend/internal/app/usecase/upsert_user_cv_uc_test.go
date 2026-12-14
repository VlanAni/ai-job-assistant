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

func TestUpsertUserCVUC_Execute(t *testing.T) {
	now := time.Now().UTC()
	createdAt := now.Add(-2 * time.Hour)
	updatedAt := now.Add(-1 * time.Hour)
	userID := uuid.New()
	existingCVID := uuid.New()
	dbErr := errors.New("db error")

	makeUserWithoutCV := func() *model.User {
		return model.RestoreUser(
			userID,
			123456789,
			pkgutils.VPtr("johndoe"),
			pkgutils.VPtr("John"),
			nil,
			model.LanguageEnglish,
			nil,
			createdAt,
			updatedAt,
		)
	}

	makeUserWithCV := func() *model.User {
		cv := model.RestoreCV(
			existingCVID,
			userID,
			"old_file",
			"/storage/cvs/old.pdf",
			createdAt,
			updatedAt,
		)
		return model.RestoreUser(
			userID,
			123456789,
			pkgutils.VPtr("johndoe"),
			pkgutils.VPtr("John"),
			nil,
			model.LanguageEnglish,
			cv,
			createdAt,
			updatedAt,
		)
	}

	tests := []struct {
		name        string
		input       dto.UpsertUserCVInput
		mockSetup   func(m *mocks.MockUserRepository)
		checkOutput func(t *testing.T, out *dto.UpsertUserCVOutput)
		wantErr     bool
		expectedErr error
	}{
		{
			name: "attach new cv when user has no cv",
			input: dto.UpsertUserCVInput{
				UserID: userID,
				FileID: "new_file",
				Path:   "/storage/cvs/new.pdf",
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(makeUserWithoutCV(), nil).Once()
				m.EXPECT().Save(mock.Anything, mock.MatchedBy(func(u *model.User) bool {
					return u.HasCV() &&
						u.CV().UserID() == userID &&
						u.CV().FileID() == "new_file" &&
						u.CV().Path() == "/storage/cvs/new.pdf"
				})).Return(nil).Once()
			},
			checkOutput: func(t *testing.T, out *dto.UpsertUserCVOutput) {
				assert.NotEqual(t, uuid.Nil, out.ID)
				assert.Equal(t, userID, out.UserID)
				assert.Equal(t, "new_file", out.FileID)
				assert.Equal(t, "/storage/cvs/new.pdf", out.Path)
			},
		},
		{
			name: "replace existing cv when user already has cv",
			input: dto.UpsertUserCVInput{
				UserID: userID,
				FileID: "updated_file",
				Path:   "/storage/cvs/updated.pdf",
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(makeUserWithCV(), nil).Once()
				m.EXPECT().Save(mock.Anything, mock.MatchedBy(func(u *model.User) bool {
					return u.HasCV() &&
						u.CV().ID() == existingCVID &&
						u.CV().FileID() == "updated_file" &&
						u.CV().Path() == "/storage/cvs/updated.pdf"
				})).Return(nil).Once()
			},
			checkOutput: func(t *testing.T, out *dto.UpsertUserCVOutput) {
				assert.Equal(t, existingCVID, out.ID)
				assert.Equal(t, userID, out.UserID)
				assert.Equal(t, "updated_file", out.FileID)
				assert.Equal(t, "/storage/cvs/updated.pdf", out.Path)
			},
		},
		{
			name: "empty user_id returns ErrInvalidInput without calling repo",
			input: dto.UpsertUserCVInput{
				UserID: uuid.Nil,
				FileID: "file_1",
				Path:   "/storage/cvs/1.pdf",
			},
			mockSetup:   func(m *mocks.MockUserRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "empty file_id returns ErrInvalidInput without calling repo",
			input: dto.UpsertUserCVInput{
				UserID: userID,
				FileID: "",
				Path:   "/storage/cvs/1.pdf",
			},
			mockSetup:   func(m *mocks.MockUserRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "empty path returns ErrInvalidInput without calling repo",
			input: dto.UpsertUserCVInput{
				UserID: userID,
				FileID: "file_1",
				Path:   "",
			},
			mockSetup:   func(m *mocks.MockUserRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "user not found returns ErrUserNotFound",
			input: dto.UpsertUserCVInput{
				UserID: userID,
				FileID: "file_1",
				Path:   "/storage/cvs/1.pdf",
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(nil, pkgerrs.ErrObjectNotFound).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUserNotFound,
		},
		{
			name: "get user db error returns ErrGetUserDB",
			input: dto.UpsertUserCVInput{
				UserID: userID,
				FileID: "file_1",
				Path:   "/storage/cvs/1.pdf",
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(nil, dbErr).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrGetUserDB,
		},
		{
			name: "save cv db error returns ErrUpsertCVDB",
			input: dto.UpsertUserCVInput{
				UserID: userID,
				FileID: "file_1",
				Path:   "/storage/cvs/1.pdf",
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(makeUserWithoutCV(), nil).Once()
				m.EXPECT().Save(mock.Anything, mock.Anything).Return(dbErr).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUpsertCVDB,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			repo := mocks.NewMockUserRepository(t)
			tt.mockSetup(repo)

			uc := NewUpsertUserCVUC(repo)
			out, err := uc.Execute(context.Background(), tt.input)

			if tt.wantErr {
				assert.Error(t, err)
				assert.Nil(t, out)
				assert.True(t, errors.Is(err, tt.expectedErr))
			} else {
				assert.NoError(t, err)
				assert.NotNil(t, out)
				tt.checkOutput(t, out)
			}
		})
	}
}
