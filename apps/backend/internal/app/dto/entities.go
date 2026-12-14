package dto

import (
	"time"

	"github.com/google/uuid"
)

type UserDTO struct {
	ID         uuid.UUID
	TelegramID int64
	Username   *string
	FirstName  *string
	LastName   *string
	Language   string
	CreatedAt  time.Time
	UpdatedAt  time.Time
}

type CVDTO struct {
	ID        uuid.UUID
	UserID    uuid.UUID
	FileID    string
	Path      string
	CreatedAt time.Time
	UpdatedAt time.Time
}

type UserSettingsDTO struct {
	ID              int64
	UserID          uuid.UUID
	Skills          []string
	Grade           *string
	EmploymentTypes []string
	Location        *string
	UpdatedAt       time.Time
}

type SalaryDTO struct {
	Text     *string
	From     *int
	To       *int
	Currency *string
}

type LocationDTO struct {
	Text    *string
	Country *string
	City    *string
}

type VacancyDTO struct {
	ID              uuid.UUID
	ExternalID      string
	Source          string
	Title           string
	Company         *string
	Salary          *SalaryDTO
	Grade           string
	EmploymentTypes []string
	Location        *LocationDTO
	Description     string
	URL             string
	PublishedAt     time.Time
	ParsedAt        time.Time
}
