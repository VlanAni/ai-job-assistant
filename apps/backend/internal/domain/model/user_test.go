package model

import (
	"testing"

	pkgutils "ai-job-assistant/backend/pkg/utils"

	"github.com/google/uuid"
	"github.com/stretchr/testify/assert"
)

func TestInterfaceLang_IsValid(t *testing.T) {
	assert.True(t, InterfaceLang(LanguageEnglish).IsValid())
	assert.True(t, InterfaceLang(LanguageChinese).IsValid())
	assert.True(t, InterfaceLang(LanguageRussian).IsValid())
	assert.False(t, InterfaceLang("DE").IsValid())
	assert.False(t, InterfaceLang("").IsValid())
}

func TestUser_New(t *testing.T) {
	username := "johndoe"
	firstName := "John"
	lastName := "Doe"

	tests := []struct {
		name       string
		telegramID int64
		username   *string
		firstName  *string
		lastName   *string
		language   *string
		wantLang   InterfaceLang
		wantErr    bool
	}{
		{
			name:       "valid full user",
			telegramID: 12345,
			username:   &username,
			firstName:  &firstName,
			lastName:   &lastName,
			language:   pkgutils.VPtr("RU"),
			wantLang:   InterfaceLang(LanguageRussian),
		},
		{
			name:       "valid nil optionals with default language",
			telegramID: 12345,
			wantLang:   InterfaceLang(LanguageDefault),
		},
		{
			name:       "negative telegram id",
			telegramID: -1,
			wantErr:    true,
		},
		{
			name:       "empty username",
			telegramID: 12345,
			username:   pkgutils.VPtr(""),
			wantErr:    true,
		},
		{
			name:       "empty first name",
			telegramID: 12345,
			firstName:  pkgutils.VPtr(""),
			wantErr:    true,
		},
		{
			name:       "empty last name",
			telegramID: 12345,
			lastName:   pkgutils.VPtr(""),
			wantErr:    true,
		},
		{
			name:       "invalid language",
			telegramID: 12345,
			language:   pkgutils.VPtr("DE"),
			wantErr:    true,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			user, err := NewUser(tt.telegramID, tt.username, tt.firstName, tt.lastName, tt.language, nil)
			if tt.wantErr {
				assert.Error(t, err)
				assert.Nil(t, user)
				return
			}

			assert.NoError(t, err)
			assert.NotEqual(t, uuid.Nil, user.ID())
			assert.Equal(t, tt.telegramID, user.TelegramID())
			assert.Equal(t, tt.username, user.Username())
			assert.Equal(t, tt.firstName, user.FirstName())
			assert.Equal(t, tt.lastName, user.LastName())
			assert.Equal(t, tt.wantLang, user.Language())
			assert.Nil(t, user.CV())
			assert.False(t, user.CreatedAt().IsZero())
			assert.False(t, user.UpdatedAt().IsZero())
		})
	}
}

func TestUser_UpdateProfile(t *testing.T) {
	user, err := NewUser(12345, nil, nil, nil, nil, nil)
	assert.NoError(t, err)

	username := "johndoe"
	firstName := "John"

	before := user.UpdatedAt()

	err = user.UpdateProfile(&username, &firstName, nil)
	assert.NoError(t, err)
	assert.Equal(t, &username, user.Username())
	assert.Equal(t, &firstName, user.FirstName())
	assert.Nil(t, user.LastName())
	assert.False(t, user.UpdatedAt().Before(before))

	err = user.UpdateProfile(pkgutils.VPtr(""), nil, nil)
	assert.Error(t, err)
	assert.Equal(t, &username, user.Username())
}

func TestUser_SetLanguage(t *testing.T) {
	user, err := NewUser(12345, nil, nil, nil, nil, nil)
	assert.NoError(t, err)
	assert.Equal(t, InterfaceLang(LanguageDefault), user.Language())

	err = user.SetLanguage(pkgutils.VPtr("CN"))
	assert.NoError(t, err)
	assert.Equal(t, InterfaceLang(LanguageChinese), user.Language())

	err = user.SetLanguage(nil)
	assert.NoError(t, err)
	assert.Equal(t, InterfaceLang(LanguageDefault), user.Language())

	err = user.SetLanguage(pkgutils.VPtr("DE"))
	assert.Error(t, err)
	assert.Equal(t, InterfaceLang(LanguageDefault), user.Language())
}

func TestUser_AttachCV(t *testing.T) {
	user, err := NewUser(12345, nil, nil, nil, nil, nil)
	assert.NoError(t, err)
	assert.False(t, user.HasCV())

	err = user.AttachCV(nil)
	assert.Error(t, err)

	otherCV, err := NewCV(uuid.New(), "file_1", "/storage/cvs/1.pdf")
	assert.NoError(t, err)

	err = user.AttachCV(otherCV)
	assert.ErrorIs(t, err, ErrCVDifferentUser)
	assert.False(t, user.HasCV())

	cv, err := NewCV(user.ID(), "file_1", "/storage/cvs/1.pdf")
	assert.NoError(t, err)

	err = user.AttachCV(cv)
	assert.NoError(t, err)
	assert.True(t, user.HasCV())
	assert.Equal(t, cv, user.CV())
}

func TestUser_UpdateCV(t *testing.T) {
	user, err := NewUser(12345, nil, nil, nil, nil, nil)
	assert.NoError(t, err)

	err = user.UpdateCV("file_2", "/storage/cvs/2.pdf")
	assert.Error(t, err)

	cv, err := NewCV(user.ID(), "file_1", "/storage/cvs/1.pdf")
	assert.NoError(t, err)
	assert.NoError(t, user.AttachCV(cv))

	userBefore := user.UpdatedAt()

	err = user.UpdateCV("", "/storage/cvs/2.pdf")
	assert.Error(t, err)
	assert.Equal(t, "file_1", cv.FileID())

	err = user.UpdateCV("file_2", "/storage/cvs/2.pdf")
	assert.NoError(t, err)
	assert.Equal(t, "file_2", cv.FileID())
	assert.Equal(t, "/storage/cvs/2.pdf", cv.Path())
	assert.False(t, user.UpdatedAt().Before(userBefore))
}

func TestUser_RemoveCV(t *testing.T) {
	user, err := NewUser(12345, nil, nil, nil, nil, nil)
	assert.NoError(t, err)

	err = user.RemoveCV()
	assert.Error(t, err)

	cv, err := NewCV(user.ID(), "file_1", "/storage/cvs/1.pdf")
	assert.NoError(t, err)
	assert.NoError(t, user.AttachCV(cv))
	assert.True(t, user.HasCV())

	userBefore := user.UpdatedAt()
	err = user.RemoveCV()
	assert.NoError(t, err)
	assert.False(t, user.HasCV())
	assert.Nil(t, user.CV())
	assert.False(t, user.UpdatedAt().Before(userBefore))
}
