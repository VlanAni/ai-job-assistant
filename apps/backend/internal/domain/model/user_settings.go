package model

import (
	"time"

	pkgerrs "ai-job-assistant/backend/pkg/errs"

	"github.com/google/uuid"
)

// ================ Rich model of UserSettings ================

type UserSettings struct {
	id              int64
	userID          uuid.UUID
	skills          []string
	grade           *Grade
	employmentTypes []EmploymentType
	location        *string
	updatedAt       time.Time
}

func NewUserSettings(
	userID uuid.UUID,
	skills []string,
	grade *Grade,
	employmentTypes []EmploymentType,
	location *string,
) (*UserSettings, error) {
	if err := validateUserSettings(userID, grade, employmentTypes, location); err != nil {
		return nil, err
	}

	if skills == nil {
		skills = []string{}
	}

	return &UserSettings{
		userID:          userID,
		skills:          skills,
		grade:           grade,
		employmentTypes: employmentTypes,
		location:        location,
		updatedAt:       time.Now().UTC(),
	}, nil
}

func RestoreUserSettings(
	id int64,
	userID uuid.UUID,
	skills []string,
	grade *Grade,
	employmentTypes []EmploymentType,
	location *string,
	updatedAt time.Time,
) *UserSettings {
	return &UserSettings{
		id:              id,
		userID:          userID,
		skills:          skills,
		grade:           grade,
		employmentTypes: employmentTypes,
		location:        location,
		updatedAt:       updatedAt,
	}
}

// ================ Read-Only ================

func (s *UserSettings) ID() int64                         { return s.id }
func (s *UserSettings) UserID() uuid.UUID                 { return s.userID }
func (s *UserSettings) Skills() []string                  { return s.skills }
func (s *UserSettings) Grade() *Grade                     { return s.grade }
func (s *UserSettings) EmploymentTypes() []EmploymentType { return s.employmentTypes }
func (s *UserSettings) Location() *string                 { return s.location }
func (s *UserSettings) UpdatedAt() time.Time              { return s.updatedAt }

// ================ Mutation ================

func (s *UserSettings) Update(
	skills []string,
	grade *Grade,
	employmentTypes []EmploymentType,
	location *string,
) error {
	if err := validateUserSettings(s.userID, grade, employmentTypes, location); err != nil {
		return err
	}

	if skills == nil {
		skills = []string{}
	}

	s.skills = skills
	s.grade = grade
	s.employmentTypes = employmentTypes
	s.location = location
	s.updatedAt = time.Now().UTC()

	return nil
}

func validateUserSettings(
	userID uuid.UUID,
	grade *Grade,
	employmentTypes []EmploymentType,
	location *string,
) error {
	if userID == uuid.Nil {
		return pkgerrs.NewValueRequiredError("user_id")
	}
	if grade != nil && !grade.IsValid() {
		return pkgerrs.NewValueInvalidError("grade")
	}
	for _, eType := range employmentTypes {
		if !eType.IsValid() {
			return pkgerrs.NewValueInvalidError("employment_types")
		}
	}
	if location != nil && len(*location) == 0 {
		return pkgerrs.NewValueInvalidError("location")
	}

	return nil
}
