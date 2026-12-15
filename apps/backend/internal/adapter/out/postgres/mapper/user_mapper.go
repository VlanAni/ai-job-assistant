package mapper

import (
	"time"

	"ai-job-assistant/backend/internal/adapter/out/postgres/sqlc"
	"ai-job-assistant/backend/internal/domain/model"

	"github.com/google/uuid"
	"github.com/jackc/pgx/v5/pgtype"
)

func ToSQLCUpdateUser(user *model.User) sqlc.UpdateUserParams {
	if user == nil {
		return sqlc.UpdateUserParams{}
	}

	var username, firstName, lastName pgtype.Text

	if user.Username() != nil {
		username = pgtype.Text{String: *user.Username(), Valid: true}
	}
	if user.FirstName() != nil {
		firstName = pgtype.Text{String: *user.FirstName(), Valid: true}
	}
	if user.LastName() != nil {
		lastName = pgtype.Text{String: *user.LastName(), Valid: true}
	}

	return sqlc.UpdateUserParams{
		ID:        user.ID(),
		Username:  username,
		FirstName: firstName,
		LastName:  lastName,
		Language:  sqlc.InterfaceLang(user.Language()),
		UpdatedAt: pgtype.Timestamptz{Time: time.Now().UTC(), Valid: true},
	}
}

func ToDomainUserByIDRow(raw sqlc.GetUserByIDRow) *model.User {
	return restoreUserWithCV(
		raw.ID, raw.TelegramID,
		raw.Username, raw.FirstName, raw.LastName,
		raw.Language, raw.CreatedAt, raw.UpdatedAt,
		raw.CvID, raw.CvFileID, raw.CvPath, raw.CvCreatedAt, raw.CvUpdatedAt,
	)
}

func ToDomainUserByTelegramIDRow(raw sqlc.GetUserByTelegramIDRow) *model.User {
	return restoreUserWithCV(
		raw.ID, raw.TelegramID,
		raw.Username, raw.FirstName, raw.LastName,
		raw.Language, raw.CreatedAt, raw.UpdatedAt,
		raw.CvID, raw.CvFileID, raw.CvPath, raw.CvCreatedAt, raw.CvUpdatedAt,
	)
}

func ToDomainUserByUsernameRow(raw sqlc.GetUserByUsernameRow) *model.User {
	return restoreUserWithCV(
		raw.ID, raw.TelegramID,
		raw.Username, raw.FirstName, raw.LastName,
		raw.Language, raw.CreatedAt, raw.UpdatedAt,
		raw.CvID, raw.CvFileID, raw.CvPath, raw.CvCreatedAt, raw.CvUpdatedAt,
	)
}

func restoreUserWithCV(
	id uuid.UUID,
	telegramID int64,
	username, firstName, lastName pgtype.Text,
	language sqlc.InterfaceLang,
	createdAt, updatedAt pgtype.Timestamptz,
	cvID pgtype.UUID,
	cvFileID, cvPath pgtype.Text,
	cvCreatedAt, cvUpdatedAt pgtype.Timestamptz,
) *model.User {
	var cv *model.CV
	if cvID.Valid {
		cv = model.RestoreCV(
			uuid.UUID(cvID.Bytes), id,
			cvFileID.String, cvPath.String,
			cvCreatedAt.Time, cvUpdatedAt.Time,
		)
	}

	return model.RestoreUser(
		id, telegramID,
		textPtr(username), textPtr(firstName), textPtr(lastName),
		model.InterfaceLang(language),
		cv,
		createdAt.Time, updatedAt.Time,
	)
}

func ToDomainCV(raw sqlc.Cv) *model.CV {
	return model.RestoreCV(
		raw.ID, raw.UserID,
		raw.FileID, raw.Path,
		raw.CreatedAt.Time, raw.UpdatedAt.Time,
	)
}

func textPtr(v pgtype.Text) *string {
	if !v.Valid {
		return nil
	}
	return &v.String
}
