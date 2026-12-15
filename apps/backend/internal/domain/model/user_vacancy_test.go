package model

import (
	"testing"

	pkgutils "ai-job-assistant/backend/pkg/utils"

	"github.com/google/uuid"
	"github.com/stretchr/testify/assert"
)

func TestUserVacancy_New(t *testing.T) {
	tests := []struct {
		name       string
		userID     uuid.UUID
		vacancyID  uuid.UUID
		matchScore *int
		wantErr    bool
	}{
		{
			name:       "valid with score",
			userID:     uuid.New(),
			vacancyID:  uuid.New(),
			matchScore: pkgutils.VPtr(85),
		},
		{
			name:      "valid unscored",
			userID:    uuid.New(),
			vacancyID: uuid.New(),
		},
		{
			name:      "missing user id",
			userID:    uuid.Nil,
			vacancyID: uuid.New(),
			wantErr:   true,
		},
		{
			name:      "missing vacancy id",
			userID:    uuid.New(),
			vacancyID: uuid.Nil,
			wantErr:   true,
		},
		{
			name:       "score below range",
			userID:     uuid.New(),
			vacancyID:  uuid.New(),
			matchScore: pkgutils.VPtr(-1),
			wantErr:    true,
		},
		{
			name:       "score above range",
			userID:     uuid.New(),
			vacancyID:  uuid.New(),
			matchScore: pkgutils.VPtr(101),
			wantErr:    true,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			uv, err := NewUserVacancy(tt.userID, tt.vacancyID, tt.matchScore, nil)
			if tt.wantErr {
				assert.Error(t, err)
				assert.Nil(t, uv)
				return
			}

			assert.NoError(t, err)
			assert.NotEqual(t, uuid.Nil, uv.ID())
			assert.Equal(t, tt.userID, uv.UserID())
			assert.Equal(t, tt.vacancyID, uv.VacancyID())
			assert.Equal(t, tt.matchScore, uv.MatchScore())
		})
	}
}

func TestUserVacancy_SetMatchResult(t *testing.T) {
	uv, err := NewUserVacancy(uuid.New(), uuid.New(), nil, nil)
	assert.NoError(t, err)

	summary := "good match"
	err = uv.SetMatchResult(90, &summary)
	assert.NoError(t, err)
	assert.Equal(t, 90, *uv.MatchScore())
	assert.Equal(t, &summary, uv.AISummary())

	err = uv.SetMatchResult(150, nil)
	assert.Error(t, err)
	assert.Equal(t, 90, *uv.MatchScore())
}

func TestUserVacancy_SetCoverLetter(t *testing.T) {
	uv, err := NewUserVacancy(uuid.New(), uuid.New(), nil, nil)
	assert.NoError(t, err)

	err = uv.SetCoverLetter("")
	assert.Error(t, err)
	assert.Nil(t, uv.CoverLetter())

	err = uv.SetCoverLetter("Hello, I am interested")
	assert.NoError(t, err)
	assert.Equal(t, "Hello, I am interested", *uv.CoverLetter())
}

func TestUserVacancy_UpdateFlags(t *testing.T) {
	uv, err := NewUserVacancy(uuid.New(), uuid.New(), nil, nil)
	assert.NoError(t, err)

	uv.UpdateFlags(pkgutils.VPtr(true), nil)
	assert.Equal(t, true, *uv.IsSeen())
	assert.Nil(t, uv.IsFavorite())

	uv.UpdateFlags(nil, pkgutils.VPtr(true))
	assert.Equal(t, true, *uv.IsSeen())
	assert.Equal(t, true, *uv.IsFavorite())
}
