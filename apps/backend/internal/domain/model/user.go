package model

import (
	"errors"
	"time"

	pkgerrs "ai-job-assistant/backend/pkg/errs"

	"github.com/google/uuid"
)

// ================ Domain Errors ================

var ErrCVDifferentUser = errors.New("cv belongs to another user")

// ================ Interface Language value object ================

type InterfaceLang string

const (
	LanguageEnglish = "EN"
	LanguageChinese = "CN"
	LanguageRussian = "RU"

	LanguageDefault = LanguageEnglish
)

func (l InterfaceLang) String() string { return string(l) }

func (l InterfaceLang) IsValid() bool {
	if l == LanguageEnglish || l == LanguageChinese ||
		l == LanguageRussian {
		return true
	}
	return false
}

// ================ Rich model of User ================

type User struct {
	id         uuid.UUID
	telegramID int64
	username   *string
	firstName  *string
	lastName   *string
	language   InterfaceLang
	cv         *CV
	createdAt  time.Time
	updatedAt  time.Time
}

func NewUser(
	telegramID int64,
	username, fName, lName, language *string,
	cv *CV,
) (*User, error) {
	if telegramID < 0 {
		return nil, pkgerrs.NewValueInvalidError("telegram_id")
	}

	if err := validateUserProfile(username, fName, lName); err != nil {
		return nil, err
	}

	lang, err := parseInterfaceLang(language)
	if err != nil {
		return nil, err
	}

	now := time.Now().UTC()

	return &User{
		id:         uuid.New(),
		telegramID: telegramID,
		username:   username,
		firstName:  fName,
		lastName:   lName,
		language:   lang,
		cv:         cv,
		createdAt:  now,
		updatedAt:  now,
	}, nil
}

func RestoreUser(
	id uuid.UUID, telegramID int64,
	username, firstName, lastName *string,
	language InterfaceLang,
	cv *CV,
	createdAt, updatedAt time.Time,
) *User {
	return &User{
		id:         id,
		telegramID: telegramID,
		username:   username,
		firstName:  firstName,
		lastName:   lastName,
		language:   language,
		cv:         cv,
		createdAt:  createdAt,
		updatedAt:  updatedAt,
	}
}

// ================ Read-Only ================

func (u *User) ID() uuid.UUID           { return u.id }
func (u *User) TelegramID() int64       { return u.telegramID }
func (u *User) Username() *string       { return u.username }
func (u *User) FirstName() *string      { return u.firstName }
func (u *User) LastName() *string       { return u.lastName }
func (u *User) Language() InterfaceLang { return u.language }
func (u *User) CV() *CV                 { return u.cv }
func (u *User) CreatedAt() time.Time    { return u.createdAt }
func (u *User) UpdatedAt() time.Time    { return u.updatedAt }

// ================ Business Logic ================

func (u *User) HasCV() bool { return u.cv != nil }

// ================ Mutation ================

func (u *User) UpdateProfile(username, firstName, lastName *string) error {
	if err := validateUserProfile(username, firstName, lastName); err != nil {
		return err
	}

	u.username = username
	u.firstName = firstName
	u.lastName = lastName
	u.updatedAt = time.Now().UTC()

	return nil
}

func (u *User) SetLanguage(language *string) error {
	lang, err := parseInterfaceLang(language)
	if err != nil {
		return err
	}

	u.language = lang
	u.updatedAt = time.Now().UTC()

	return nil
}

func (u *User) AttachCV(cv *CV) error {
	if cv == nil {
		return pkgerrs.NewValueRequiredError("cv")
	}
	if cv.UserID() != u.id {
		return ErrCVDifferentUser
	}

	u.cv = cv
	u.updatedAt = time.Now().UTC()

	return nil
}

func (u *User) UpdateCV(fileID, path string) error {
	if u.cv == nil {
		return pkgerrs.NewObjectNotFoundError("cv", u.id.String())
	}

	if err := u.cv.Update(fileID, path); err != nil {
		return err
	}

	u.updatedAt = time.Now().UTC()

	return nil
}

func (u *User) RemoveCV() error {
	if u.cv == nil {
		return pkgerrs.NewObjectNotFoundError("cv", u.id.String())
	}

	u.cv = nil
	u.updatedAt = time.Now().UTC()

	return nil
}

func validateUserProfile(username, firstName, lastName *string) error {
	if username != nil && len(*username) == 0 {
		return pkgerrs.NewValueInvalidError("username")
	}
	if firstName != nil && len(*firstName) == 0 {
		return pkgerrs.NewValueInvalidError("first_name")
	}
	if lastName != nil && len(*lastName) == 0 {
		return pkgerrs.NewValueInvalidError("last_name")
	}

	return nil
}

func parseInterfaceLang(language *string) (InterfaceLang, error) {
	if language == nil {
		return LanguageDefault, nil
	}

	lang := InterfaceLang(*language)
	if !lang.IsValid() {
		return "", pkgerrs.NewValueInvalidError("language")
	}

	return lang, nil
}
