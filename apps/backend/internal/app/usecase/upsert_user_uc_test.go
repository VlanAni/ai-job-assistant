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

func TestUpsertUserUC_Execute(t *testing.T) {
	now := time.Now().UTC()
	createdAt := now.Add(-2 * time.Hour)
	updatedAt := now.Add(-1 * time.Hour)
	dbErr := errors.New("db error")

	tests := []struct {
		name        string
		input       dto.UpsertUserInput
		mockSetup   func(m *mocks.MockUserRepository)
		checkOutput func(t *testing.T, out *dto.UpsertUserOutput)
		wantErr     bool
		expectedErr error
	}{
		{
			name: "create new user with full fields",
			input: dto.UpsertUserInput{
				TelegramID: 123456789,
				Username:   pkgutils.VPtr("johndoe"),
				FirstName:  pkgutils.VPtr("John"),
				LastName:   pkgutils.VPtr("Doe"),
				Language:   pkgutils.VPtr("RU"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(nil, pkgerrs.ErrObjectNotFound).Once()
				m.EXPECT().Save(mock.Anything, mock.MatchedBy(func(u *model.User) bool {
					return u.TelegramID() == 123456789 &&
						u.Username() != nil && *u.Username() == "johndoe" &&
						u.FirstName() != nil && *u.FirstName() == "John" &&
						u.LastName() != nil && *u.LastName() == "Doe" &&
						u.Language() == model.LanguageRussian
				})).Return(nil).Once()
			},
			checkOutput: func(t *testing.T, out *dto.UpsertUserOutput) {
				assert.True(t, out.Created)
				assert.NotEqual(t, uuid.Nil, out.User.ID)
				assert.Equal(t, int64(123456789), out.User.TelegramID)
				assert.Equal(t, pkgutils.VPtr("johndoe"), out.User.Username)
				assert.Equal(t, pkgutils.VPtr("John"), out.User.FirstName)
				assert.Equal(t, pkgutils.VPtr("Doe"), out.User.LastName)
				assert.Equal(t, model.LanguageRussian, out.User.Language)
			},
		},
		{
			name: "create new user with default language",
			input: dto.UpsertUserInput{
				TelegramID: 123456789,
				FirstName:  pkgutils.VPtr("John"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(nil, pkgerrs.ErrObjectNotFound).Once()
				m.EXPECT().Save(mock.Anything, mock.MatchedBy(func(u *model.User) bool {
					return u.TelegramID() == 123456789 && u.Language() == model.LanguageDefault
				})).Return(nil).Once()
			},
			checkOutput: func(t *testing.T, out *dto.UpsertUserOutput) {
				assert.True(t, out.Created)
				assert.Equal(t, model.LanguageDefault, out.User.Language)
			},
		},
		{
			name: "update existing user keeping language when nil",
			input: dto.UpsertUserInput{
				TelegramID: 123456789,
				Username:   pkgutils.VPtr("newjohn"),
				FirstName:  pkgutils.VPtr("Johnny"),
				LastName:   pkgutils.VPtr("Doe"),
				Language:   nil,
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				existing := model.RestoreUser(
					uuid.New(),
					123456789,
					pkgutils.VPtr("johndoe"),
					pkgutils.VPtr("John"),
					pkgutils.VPtr("Doe"),
					model.LanguageRussian,
					nil,
					createdAt,
					updatedAt,
				)
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(existing, nil).Once()
				m.EXPECT().Update(mock.Anything, mock.MatchedBy(func(u *model.User) bool {
					return u.ID() == existing.ID() &&
						u.Username() != nil && *u.Username() == "newjohn" &&
						u.FirstName() != nil && *u.FirstName() == "Johnny" &&
						u.Language() == model.LanguageRussian
				})).Return(nil).Once()
			},
			checkOutput: func(t *testing.T, out *dto.UpsertUserOutput) {
				assert.False(t, out.Created)
				assert.Equal(t, pkgutils.VPtr("newjohn"), out.User.Username)
				assert.Equal(t, pkgutils.VPtr("Johnny"), out.User.FirstName)
				assert.Equal(t, model.LanguageRussian, out.User.Language)
			},
		},
		{
			name: "update existing user with new language",
			input: dto.UpsertUserInput{
				TelegramID: 123456789,
				FirstName:  pkgutils.VPtr("John"),
				Language:   pkgutils.VPtr("CN"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				existing := model.RestoreUser(
					uuid.New(),
					123456789,
					nil,
					pkgutils.VPtr("John"),
					nil,
					model.LanguageEnglish,
					nil,
					createdAt,
					updatedAt,
				)
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(existing, nil).Once()
				m.EXPECT().Update(mock.Anything, mock.MatchedBy(func(u *model.User) bool {
					return u.Language() == model.LanguageChinese
				})).Return(nil).Once()
			},
			checkOutput: func(t *testing.T, out *dto.UpsertUserOutput) {
				assert.False(t, out.Created)
				assert.Equal(t, model.LanguageChinese, out.User.Language)
			},
		},
		{
			name: "invalid telegram_id returns ErrInvalidInput without calling repo",
			input: dto.UpsertUserInput{
				TelegramID: 0,
				FirstName:  pkgutils.VPtr("John"),
			},
			mockSetup:   func(m *mocks.MockUserRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "negative telegram_id returns ErrInvalidInput without calling repo",
			input: dto.UpsertUserInput{
				TelegramID: -10,
				FirstName:  pkgutils.VPtr("John"),
			},
			mockSetup:   func(m *mocks.MockUserRepository) {},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "get by telegram id db error returns ErrGetUserDB",
			input: dto.UpsertUserInput{
				TelegramID: 123456789,
				FirstName:  pkgutils.VPtr("John"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(nil, dbErr).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrGetUserDB,
		},
		{
			name: "create with invalid language returns ErrInvalidInput",
			input: dto.UpsertUserInput{
				TelegramID: 123456789,
				FirstName:  pkgutils.VPtr("John"),
				Language:   pkgutils.VPtr("DE"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(nil, pkgerrs.ErrObjectNotFound).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "create save conflict returns ErrUsernameAlreadyExists",
			input: dto.UpsertUserInput{
				TelegramID: 123456789,
				Username:   pkgutils.VPtr("taken"),
				FirstName:  pkgutils.VPtr("John"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(nil, pkgerrs.ErrObjectNotFound).Once()
				m.EXPECT().Save(mock.Anything, mock.Anything).Return(pkgerrs.ErrObjectAlreadyExists).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUsernameAlreadyExists,
		},
		{
			name: "create save db error returns ErrUpsertUserDB",
			input: dto.UpsertUserInput{
				TelegramID: 123456789,
				FirstName:  pkgutils.VPtr("John"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(nil, pkgerrs.ErrObjectNotFound).Once()
				m.EXPECT().Save(mock.Anything, mock.Anything).Return(dbErr).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUpsertUserDB,
		},
		{
			name: "update with empty username returns ErrInvalidInput",
			input: dto.UpsertUserInput{
				TelegramID: 123456789,
				Username:   pkgutils.VPtr(""),
				FirstName:  pkgutils.VPtr("John"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				existing := model.RestoreUser(uuid.New(), 123456789, nil, pkgutils.VPtr("John"), nil, model.LanguageEnglish, nil, createdAt, updatedAt)
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(existing, nil).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "update with invalid language returns ErrInvalidInput",
			input: dto.UpsertUserInput{
				TelegramID: 123456789,
				FirstName:  pkgutils.VPtr("John"),
				Language:   pkgutils.VPtr("FR"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				existing := model.RestoreUser(uuid.New(), 123456789, nil, pkgutils.VPtr("John"), nil, model.LanguageEnglish, nil, createdAt, updatedAt)
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(existing, nil).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrInvalidInput,
		},
		{
			name: "update conflict returns ErrUsernameAlreadyExists",
			input: dto.UpsertUserInput{
				TelegramID: 123456789,
				Username:   pkgutils.VPtr("taken"),
				FirstName:  pkgutils.VPtr("John"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				existing := model.RestoreUser(uuid.New(), 123456789, nil, pkgutils.VPtr("John"), nil, model.LanguageEnglish, nil, createdAt, updatedAt)
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(existing, nil).Once()
				m.EXPECT().Update(mock.Anything, mock.Anything).Return(pkgerrs.ErrObjectAlreadyExists).Once()
			},
			wantErr:     true,
			expectedErr: ucerrs.ErrUsernameAlreadyExists,
		},
		{
			name: "update db error returns ErrUpdateUserDB",
			input: dto.UpsertUserInput{
				TelegramID: 123456789,
				FirstName:  pkgutils.VPtr("John"),
			},
			mockSetup: func(m *mocks.MockUserRepository) {
				existing := model.RestoreUser(uuid.New(), 123456789, nil, pkgutils.VPtr("John"), nil, model.LanguageEnglish, nil, createdAt, updatedAt)
				m.EXPECT().GetByTelegramID(mock.Anything, int64(123456789)).Return(existing, nil).Once()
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

			uc := NewUpsertUserUC(repo)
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
