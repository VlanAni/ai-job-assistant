package model

import (
	"time"

	pkgerrs "ai-job-assistant/backend/pkg/errs"

	"github.com/google/uuid"
)

// ================ Rich model of UserVacancy ================

type UserVacancy struct {
	id          uuid.UUID
	userID      uuid.UUID
	vacancyID   uuid.UUID
	matchScore  *int
	aiSummary   *string
	coverLetter *string
	isSeen      *bool
	isFavorite  *bool
	createdAt   time.Time
	updatedAt   time.Time
}

func NewUserVacancy(
	userID, vacancyID uuid.UUID,
	matchScore *int,
	aiSummary *string,
) (*UserVacancy, error) {
	if userID == uuid.Nil {
		return nil, pkgerrs.NewValueRequiredError("user_id")
	}
	if vacancyID == uuid.Nil {
		return nil, pkgerrs.NewValueRequiredError("vacancy_id")
	}
	if err := validateMatchScore(matchScore); err != nil {
		return nil, err
	}

	now := time.Now().UTC()

	return &UserVacancy{
		id:         uuid.New(),
		userID:     userID,
		vacancyID:  vacancyID,
		matchScore: matchScore,
		aiSummary:  aiSummary,
		createdAt:  now,
		updatedAt:  now,
	}, nil
}

func RestoreUserVacancy(
	id, userID, vacancyID uuid.UUID,
	matchScore *int,
	aiSummary, coverLetter *string,
	isSeen, isFavorite *bool,
	createdAt, updatedAt time.Time,
) *UserVacancy {
	return &UserVacancy{
		id:          id,
		userID:      userID,
		vacancyID:   vacancyID,
		matchScore:  matchScore,
		aiSummary:   aiSummary,
		coverLetter: coverLetter,
		isSeen:      isSeen,
		isFavorite:  isFavorite,
		createdAt:   createdAt,
		updatedAt:   updatedAt,
	}
}

// ================ Read-Only ================

func (uv *UserVacancy) ID() uuid.UUID        { return uv.id }
func (uv *UserVacancy) UserID() uuid.UUID    { return uv.userID }
func (uv *UserVacancy) VacancyID() uuid.UUID { return uv.vacancyID }
func (uv *UserVacancy) MatchScore() *int     { return uv.matchScore }
func (uv *UserVacancy) AISummary() *string   { return uv.aiSummary }
func (uv *UserVacancy) CoverLetter() *string { return uv.coverLetter }
func (uv *UserVacancy) IsSeen() *bool        { return uv.isSeen }
func (uv *UserVacancy) IsFavorite() *bool    { return uv.isFavorite }
func (uv *UserVacancy) CreatedAt() time.Time { return uv.createdAt }
func (uv *UserVacancy) UpdatedAt() time.Time { return uv.updatedAt }

// ================ Mutation ================

func (uv *UserVacancy) SetMatchResult(matchScore int, aiSummary *string) error {
	if err := validateMatchScore(&matchScore); err != nil {
		return err
	}

	uv.matchScore = &matchScore
	uv.aiSummary = aiSummary
	uv.updatedAt = time.Now().UTC()

	return nil
}

func (uv *UserVacancy) SetCoverLetter(coverLetter string) error {
	if coverLetter == "" {
		return pkgerrs.NewValueRequiredError("cover_letter")
	}

	uv.coverLetter = &coverLetter
	uv.updatedAt = time.Now().UTC()

	return nil
}

func (uv *UserVacancy) UpdateFlags(isSeen, isFavorite *bool) {
	if isSeen != nil {
		uv.isSeen = isSeen
	}
	if isFavorite != nil {
		uv.isFavorite = isFavorite
	}
	uv.updatedAt = time.Now().UTC()
}

func validateMatchScore(matchScore *int) error {
	if matchScore != nil && (*matchScore < 0 || *matchScore > 100) {
		return pkgerrs.NewValueInvalidError("match_score")
	}
	return nil
}
