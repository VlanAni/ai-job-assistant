package port

import (
	"context"

	"ai-job-assistant/backend/internal/domain/model"

	"github.com/google/uuid"
)

type ListRecommendationsQuery struct {
	UserID     uuid.UUID
	MinScore   *int
	IsSeen     *bool
	IsFavorite *bool
	Limit      int32
	Offset     int32
}

type Recommendation struct {
	UserVacancy *model.UserVacancy
	Vacancy     *model.Vacancy
}

type RecommendationPage struct {
	Items []*Recommendation
	Total int64
}

type MatchingTask struct {
	UserID    uuid.UUID
	VacancyID uuid.UUID
	Settings  *model.UserSettings
	CVPath    *string
	Vacancy   *model.Vacancy
}

type UserVacancyRepository interface {
	SaveMatchResults(ctx context.Context, results []*model.UserVacancy) (int, error)
	ListPendingTasks(ctx context.Context, limit int32) ([]*MatchingTask, error)
	ListRecommendations(ctx context.Context, query ListRecommendationsQuery) (*RecommendationPage, error)
	GetRecommendation(ctx context.Context, userID, vacancyID uuid.UUID) (*Recommendation, error)
	UpdateFlags(ctx context.Context, userID, vacancyID uuid.UUID, isSeen, isFavorite *bool) (*model.UserVacancy, error)
	UpdateCoverLetter(ctx context.Context, userID, vacancyID uuid.UUID, coverLetter string) (*model.UserVacancy, error)
}
