package model

import (
	"testing"

	pkgutils "ai-job-assistant/backend/pkg/utils"

	"github.com/google/uuid"
	"github.com/stretchr/testify/assert"
)

func TestUserSettings_New(t *testing.T) {
	validGrade := GradeJunior
	invalidGrade := Grade("director")

	tests := []struct {
		name            string
		userID          uuid.UUID
		grade           *Grade
		employmentTypes []EmploymentType
		location        *string
		wantErr         bool
	}{
		{
			name:            "valid settings",
			userID:          uuid.New(),
			grade:           &validGrade,
			employmentTypes: []EmploymentType{EmploymentRemote},
			location:        pkgutils.VPtr("Moscow"),
		},
		{
			name:     "valid nil optionals",
			userID:   uuid.New(),
			grade:    nil,
			location: nil,
		},
		{
			name:    "missing user id",
			userID:  uuid.Nil,
			wantErr: true,
		},
		{
			name:    "invalid grade",
			userID:  uuid.New(),
			grade:   &invalidGrade,
			wantErr: true,
		},
		{
			name:            "invalid employment type",
			userID:          uuid.New(),
			employmentTypes: []EmploymentType{"gig"},
			wantErr:         true,
		},
		{
			name:     "empty location",
			userID:   uuid.New(),
			location: pkgutils.VPtr(""),
			wantErr:  true,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			settings, err := NewUserSettings(tt.userID, nil, tt.grade, tt.employmentTypes, tt.location)
			if tt.wantErr {
				assert.Error(t, err)
				assert.Nil(t, settings)
				return
			}

			assert.NoError(t, err)
			assert.Equal(t, tt.userID, settings.UserID())
			assert.Equal(t, tt.grade, settings.Grade())
			assert.Equal(t, tt.employmentTypes, settings.EmploymentTypes())
			assert.Equal(t, tt.location, settings.Location())
			assert.NotNil(t, settings.Skills())
			assert.False(t, settings.UpdatedAt().IsZero())
		})
	}
}

func TestUserSettings_Update(t *testing.T) {
	settings, err := NewUserSettings(uuid.New(), nil, nil, nil, nil)
	assert.NoError(t, err)

	before := settings.UpdatedAt()
	grade := GradeSenior
	location := "Remote"

	err = settings.Update([]string{"Go"}, &grade, []EmploymentType{EmploymentHybrid}, &location)
	assert.NoError(t, err)
	assert.Equal(t, []string{"Go"}, settings.Skills())
	assert.Equal(t, &grade, settings.Grade())
	assert.Equal(t, []EmploymentType{EmploymentHybrid}, settings.EmploymentTypes())
	assert.Equal(t, &location, settings.Location())
	assert.False(t, settings.UpdatedAt().Before(before))

	invalidGrade := Grade("director")
	err = settings.Update(nil, &invalidGrade, nil, nil)
	assert.Error(t, err)
	assert.Equal(t, &grade, settings.Grade())
}
