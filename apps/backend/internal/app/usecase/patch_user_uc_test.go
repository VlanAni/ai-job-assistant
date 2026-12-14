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

func TestPatchUserUC_Execute(t *testing.T) {
	now := time.Now().UTC()
	createdAt := now.Add(-2 * time.Hour)
	updatedAt := now.Add(-1 * time.Hour)
	userID := uuid.New()
	dbErr := errors.New("db error")

	makeExisting := func() *model.User {
		return model.RestoreUser(
			userID,
			123456789,
			pkgutils.VPtr("johndoe"),
			pkgutils.VPtr("John"),
			pkgutils.VPtr("Doe"),
			model.LanguageEnglish,
			nil,
			createdAt,
			updatedAt,
		)
	}

	tests := []struct {
		name        string
		input       dto.PatchUserInput
		mockSetup   func(m *mocks.MockUserRepository)
		checkOutput func(t *testing.T, out *dto.PatchUserOutput)
		wantErr     bool
		expectedErr error
	}{
		{
			name: "patch only username preserves other fields",
			input: dto.PatchUserInput{
				ID:       userID,
				Username: pkgutils.VPtr("newjohn"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(makeExisting(), nil).Once()
				m.EXPECT().Update(mock.Anything, mock.MatchedBy(func(u *model.User) bool {
					return u.Username() != nil && *u.Username() == "newjohn" &&
						u.FirstName() != nil && *u.FirstName() == "John" &&
						u.LastName() != nil && *u.LastName() == "Doe" &&
						u.Language() == model.LanguageEnglish
				})).Return(nil).Once()
			},
			checkOutput: func(t *testing.T, out *dto.PatchUserOutput) {
				assert.Equal(t, userID, out.ID)
				assert.Equal(t, pkgutils.VPtr("newjohn"), out.Username)
				assert.Equal(t, pkgutils.VPtr("John"), out.FirstName)
				assert.Equal(t, pkgutils.VPtr("Doe"), out.LastName)
				assert.Equal(t, model.LanguageEnglish, out.Language)
			},
		},
		{
			name: "patch only language preserves profile",
			input: dto.PatchUserInput{
				ID:       userID,
				Language: pkgutils.VPtr("RU"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(makeExisting(), nil).Once()
				m.EXPECT().Update(mock.Anything, mock.MatchedBy(func(u *model.User) bool {
					return u.Username() != nil && *u.Username() == "johndoe" &&
						u.Language() == model.LanguageRussian
				})).Return(nil).Once()
			},
			checkOutput: func(t *testing.T, out *dto.PatchUserOutput) {
				assert.Equal(t, model.LanguageRussian, out.Language)
				assert.Equal(t, pkgutils.VPtr("johndoe"), out.Username)
			},
		},
		{
			name: "patch with no fields does not call Update",
			input: dto.PatchUserInput{
				ID: userID,
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(makeExisting(), nil).Once()
			},
			checkOutput: func(t *testing.T, out *dto.PatchUserOutput) {
				assert.Equal(t, userID, out.ID)
				assert.Equal(t, pkgutils.VPtr("johndoe"), out.Username)
			},
		},
		{
			name:        "empty id returns ErrInvalidInput without calling repo",
			input:       dto.PatchUserInput{ID: uuid.Nil},
			mockSetup:   func(m *mocks.MockUserRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:  "user not found returns ErrUserNotFound",
			input: dto.PatchUserInput{ID: userID, Username: pkgutils.VPtr("newjohn")},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(nil, pkgerrs.ErrObjectNotFound).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUserNotFound,
		},
		{
			name:  "get by id db error returns ErrGetUserDB",
			input: dto.PatchUserInput{ID: userID, Username: pkgutils.VPtr("newjohn")},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(nil, dbErr).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrGetUserDB,
		},
		{
			name:  "empty username returns ErrInvalidInput",
			input: dto.PatchUserInput{ID: userID, Username: pkgutils.VPtr("")},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(makeExisting(), nil).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:  "invalid language returns ErrInvalidInput",
			input: dto.PatchUserInput{ID: userID, Language: pkgutils.VPtr("DE")},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(makeExisting(), nil).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name:  "username conflict returns ErrUsernameAlreadyExists",
			input: dto.PatchUserInput{ID: userID, Username: pkgutils.VPtr("taken")},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(makeExisting(), nil).Once()
				m.EXPECT().Update(mock.Anything, mock.Anything).Return(pkgerrs.ErrObjectAlreadyExists).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUsernameAlreadyExists,
		},
		{
			name:  "update db error returns ErrUpdateUserDB",
			input: dto.PatchUserInput{ID: userID, FirstName: pkgutils.VPtr("Jane")},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByID(mock.Anything, userID).Return(makeExisting(), nil).Once()
				m.EXPECT().Update(mock.Anything, mock.Anything).Return(dbErr).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUpdateUserDB,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			repo := mocks.NewMockUserRepository(t)
			tt.mockSetup(repo)

			uc := NewPatchUserUC(repo)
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
