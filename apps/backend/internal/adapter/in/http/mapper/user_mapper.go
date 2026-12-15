package mapper

import (
	httpdto "ai-job-assistant/backend/internal/adapter/in/http/dto"
	appdto "ai-job-assistant/backend/internal/app/dto"

	"github.com/google/uuid"
)

func toUserResponse(u *appdto.UserDTO) httpdto.UserResponse {
	if u == nil {
		return httpdto.UserResponse{}
	}
	return httpdto.UserResponse{
		ID:         u.ID.String(),
		TelegramID: u.TelegramID,
		Username:   u.Username,
		FirstName:  u.FirstName,
		LastName:   u.LastName,
		Language:   u.Language,
		CreatedAt:  u.CreatedAt,
		UpdatedAt:  u.UpdatedAt,
	}
}

func toCVResponse(cv *appdto.CVDTO) httpdto.CVResponse {
	if cv == nil {
		return httpdto.CVResponse{}
	}
	return httpdto.CVResponse{
		ID:        cv.ID.String(),
		UserID:    cv.UserID.String(),
		FileID:    cv.FileID,
		Path:      cv.Path,
		CreatedAt: cv.CreatedAt,
		UpdatedAt: cv.UpdatedAt,
	}
}

func toUserSettingsResponse(s *appdto.UserSettingsDTO) httpdto.UserSettingsResponse {
	if s == nil {
		return httpdto.UserSettingsResponse{}
	}
	return httpdto.UserSettingsResponse{
		ID:              s.ID,
		UserID:          s.UserID.String(),
		Skills:          s.Skills,
		Grade:           s.Grade,
		EmploymentTypes: s.EmploymentTypes,
		Location:        s.Location,
		UpdatedAt:       s.UpdatedAt,
	}
}

func MapRequestToUpsertUser(req httpdto.UpsertUserRequest) appdto.UpsertUserInput {
	return appdto.UpsertUserInput{
		TelegramID: req.TelegramID,
		Username:   req.Username,
		FirstName:  req.FirstName,
		LastName:   req.LastName,
		Language:   req.Language,
	}
}

func MapOutputToUpsertUser(out *appdto.UpsertUserOutput) httpdto.UpsertUserResponse {
	if out == nil {
		return httpdto.UpsertUserResponse{}
	}
	return httpdto.UpsertUserResponse(toUserResponse(&out.User))
}

func MapRequestToLookupUser(req httpdto.LookupUserRequest) appdto.LookupUserInput {
	return appdto.LookupUserInput{
		TelegramID: req.TelegramID,
		Username:   req.Username,
	}
}

func MapOutputToLookupUser(out *appdto.LookupUserOutput) httpdto.LookupUserResponse {
	if out == nil {
		return httpdto.LookupUserResponse{}
	}
	u := appdto.UserDTO(*out)
	return httpdto.LookupUserResponse(toUserResponse(&u))
}

func MapRequestToGetUser(req httpdto.GetUserRequest) appdto.GetUserInput {
	id, _ := uuid.Parse(req.ID)
	return appdto.GetUserInput{ID: id}
}

func MapOutputToGetUser(out *appdto.GetUserOutput) httpdto.GetUserResponse {
	if out == nil {
		return httpdto.GetUserResponse{}
	}
	u := appdto.UserDTO(*out)
	return httpdto.GetUserResponse(toUserResponse(&u))
}

func MapRequestToPatchUser(req httpdto.PatchUserRequest) appdto.PatchUserInput {
	id, _ := uuid.Parse(req.ID)
	return appdto.PatchUserInput{
		ID:        id,
		Username:  req.Username,
		FirstName: req.FirstName,
		LastName:  req.LastName,
		Language:  req.Language,
	}
}

func MapOutputToPatchUser(out *appdto.PatchUserOutput) httpdto.PatchUserResponse {
	if out == nil {
		return httpdto.PatchUserResponse{}
	}
	u := appdto.UserDTO(*out)
	return httpdto.PatchUserResponse(toUserResponse(&u))
}

func MapRequestToGetUserCV(req httpdto.GetUserCVRequest) appdto.GetUserCVInput {
	id, _ := uuid.Parse(req.ID)
	return appdto.GetUserCVInput{UserID: id}
}

func MapOutputToGetUserCV(out *appdto.GetUserCVOutput) httpdto.GetUserCVResponse {
	if out == nil {
		return httpdto.GetUserCVResponse{}
	}
	cv := appdto.CVDTO(*out)
	return httpdto.GetUserCVResponse(toCVResponse(&cv))
}

func MapRequestToUpsertUserCV(req httpdto.UpsertUserCVRequest) appdto.UpsertUserCVInput {
	id, _ := uuid.Parse(req.ID)
	return appdto.UpsertUserCVInput{
		UserID: id,
		FileID: req.FileID,
		Path:   req.Path,
	}
}

func MapOutputToUpsertUserCV(out *appdto.UpsertUserCVOutput) httpdto.UpsertUserCVResponse {
	if out == nil {
		return httpdto.UpsertUserCVResponse{}
	}
	cv := appdto.CVDTO(*out)
	return httpdto.UpsertUserCVResponse(toCVResponse(&cv))
}

func MapRequestToDeleteUserCV(req httpdto.DeleteUserCVRequest) appdto.DeleteUserCVInput {
	id, _ := uuid.Parse(req.ID)
	return appdto.DeleteUserCVInput{UserID: id}
}

func MapRequestToGetUserSettings(req httpdto.GetUserSettingsRequest) appdto.GetUserSettingsInput {
	id, _ := uuid.Parse(req.ID)
	return appdto.GetUserSettingsInput{UserID: id}
}

func MapOutputToGetUserSettings(out *appdto.GetUserSettingsOutput) httpdto.GetUserSettingsResponse {
	if out == nil {
		return httpdto.GetUserSettingsResponse{}
	}
	s := appdto.UserSettingsDTO(*out)
	return httpdto.GetUserSettingsResponse(toUserSettingsResponse(&s))
}

func MapRequestToUpsertUserSettings(req httpdto.UpsertUserSettingsRequest) appdto.UpsertUserSettingsInput {
	id, _ := uuid.Parse(req.ID)
	return appdto.UpsertUserSettingsInput{
		UserID:          id,
		Skills:          req.Skills,
		Grade:           req.Grade,
		EmploymentTypes: req.EmploymentTypes,
		Location:        req.Location,
	}
}

func MapOutputToUpsertUserSettings(out *appdto.UpsertUserSettingsOutput) httpdto.UpsertUserSettingsResponse {
	if out == nil {
		return httpdto.UpsertUserSettingsResponse{}
	}
	s := appdto.UserSettingsDTO(*out)
	return httpdto.UpsertUserSettingsResponse(toUserSettingsResponse(&s))
}
