package mapper

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"

	httpdto "ai-job-assistant/backend/internal/adapter/in/http/dto"
	ucerrs "ai-job-assistant/backend/internal/app/errs"
	pkgerrs "ai-job-assistant/backend/pkg/errs"

	"github.com/labstack/echo/v4"
)

func MapErrorToResponse(out *pkgerrs.OutErr, requestID string) httpdto.ErrorResponse {
	details := make([]httpdto.ErrorDetail, len(out.Details))
	for i, d := range out.Details {
		details[i] = httpdto.ErrorDetail{
			Location: d.Location,
			Field:    d.Field,
			Reason:   d.Reason,
			Message:  d.Message,
		}
	}

	return httpdto.ErrorResponse{
		Error: httpdto.ErrorBody{
			Code:      httpdto.ErrorCode(out.Code),
			Message:   out.Message,
			Details:   details,
			RequestID: requestID,
		},
	}
}

func HttpError(err error) *pkgerrs.OutErr {
	if err == nil {
		return nil
	}

	var (
		syntaxErr *json.SyntaxError
		typeErr   *json.UnmarshalTypeError
	)
	switch {
	case errors.Is(err, pkgerrs.ErrInvalidJSON),
		errors.Is(err, io.ErrUnexpectedEOF),
		errors.Is(err, io.EOF),
		errors.As(err, &syntaxErr):
		return invalidRequest("The request body is not valid JSON.", nil, err)
	case errors.As(err, &typeErr):
		field := typeErr.Field
		msg := fmt.Sprintf("%s has an invalid type", field)
		if typeErr.Type != nil {
			msg = fmt.Sprintf("%s must be of type %s", field, typeErr.Type.String())
		}
		return invalidRequest("One or more parameters are invalid.", []pkgerrs.FieldError{{
			Location: pkgerrs.LocationBody,
			Field:    field,
			Reason:   pkgerrs.ReasonInvalidValue,
			Message:  msg,
		}}, err)
	case errors.Is(err, pkgerrs.ErrInvalidIdentifier):
		return invalidRequest("One or more parameters are invalid.", []pkgerrs.FieldError{{
			Location: pkgerrs.LocationPath,
			Field:    "id",
			Reason:   pkgerrs.ReasonMalformed,
			Message:  "id must be a valid UUID",
		}}, err)
	}

	var httpErr *echo.HTTPError
	if errors.As(err, &httpErr) {
		switch httpErr.Code {
		case http.StatusBadRequest:
			msg := "The request is malformed."
			if m, ok := httpErr.Message.(string); ok && m != "" {
				msg = m
			}
			return invalidRequest(msg, nil, err)
		case http.StatusUnauthorized:
			return outError(http.StatusUnauthorized, httpdto.ErrorCodeUnauthenticated, "Authentication is required to access this resource.", nil, err)
		case http.StatusForbidden:
			return outError(http.StatusForbidden, httpdto.ErrorCodePermissionDenied, "You do not have permission to access this resource.", nil, err)
		case http.StatusNotFound:
			return outError(http.StatusNotFound, httpdto.ErrorCodeNotFound, "The requested resource does not exist.", nil, err)
		case http.StatusRequestEntityTooLarge:
			return outError(http.StatusRequestEntityTooLarge, httpdto.ErrorCodePayloadTooLarge, "The uploaded file is too large.", nil, err)
		case http.StatusUnsupportedMediaType:
			return outError(http.StatusUnsupportedMediaType, httpdto.ErrorCodeUnsupportedMediaType, "The request content type is not supported.", nil, err)
		case http.StatusTooManyRequests:
			return outError(http.StatusTooManyRequests, httpdto.ErrorCodeRateLimited, "Too many requests. Please retry later.", nil, err)
		default:
			if httpErr.Code >= http.StatusInternalServerError || httpErr.Code < http.StatusBadRequest {
				return internalError(err)
			}
			return invalidRequest(http.StatusText(httpErr.Code), nil, err)
		}
	}

	var w *ucerrs.WrappedError
	if errors.As(err, &w) {
		if errors.Is(err, ucerrs.ErrInvalidInput) {
			return invalidInput(err)
		}
		return internalError(w.Reason)
	}

	switch {
	case errors.Is(err, pkgerrs.ErrValueIsRequired),
		errors.Is(err, pkgerrs.ErrValueIsInvalid):
		return invalidInput(err)

	case errors.Is(err, pkgerrs.ErrTokenExpired):
		return outError(http.StatusUnauthorized, httpdto.ErrorCodeTokenExpired, "The access token has expired. Log in again via POST /auth/telegram.", nil, err)

	case errors.Is(err, pkgerrs.ErrNotAuthenticated):
		return outError(http.StatusUnauthorized, httpdto.ErrorCodeUnauthenticated, "Authentication is required to access this resource.", nil, err)

	case errors.Is(err, pkgerrs.ErrPermissionDenied):
		return outError(http.StatusForbidden, httpdto.ErrorCodePermissionDenied, "The authenticated user cannot access another user's data.", nil, err)

	case errors.Is(err, ucerrs.ErrVacancyNotFound):
		return outError(http.StatusNotFound, httpdto.ErrorCodeNotFound, "Vacancy not found.", nil, err)

	case errors.Is(err, ucerrs.ErrUserNotFound):
		return outError(http.StatusNotFound, httpdto.ErrorCodeNotFound, "User not found.", nil, err)

	case errors.Is(err, ucerrs.ErrCVNotFound):
		return outError(http.StatusNotFound, httpdto.ErrorCodeNotFound, "The user has not uploaded a CV yet.", nil, err)

	case errors.Is(err, ucerrs.ErrUserSettingsNotFound):
		return outError(http.StatusNotFound, httpdto.ErrorCodeNotFound, "User settings not found.", nil, err)

	case errors.Is(err, pkgerrs.ErrObjectNotFound):
		return outError(http.StatusNotFound, httpdto.ErrorCodeNotFound, "The requested resource does not exist.", nil, err)

	case errors.Is(err, ucerrs.ErrVacancyAlreadyExists):
		return outError(http.StatusConflict, httpdto.ErrorCodeConflict, "A vacancy with this source and external_id already exists.", []pkgerrs.FieldError{{
			Location: pkgerrs.LocationBody,
			Field:    "external_id",
			Reason:   pkgerrs.ReasonAlreadyExists,
			Message:  "vacancy with this source and external_id already exists",
		}}, err)

	case errors.Is(err, ucerrs.ErrUsernameAlreadyExists):
		return outError(http.StatusConflict, httpdto.ErrorCodeConflict, "This username is already taken.", []pkgerrs.FieldError{{
			Location: pkgerrs.LocationBody,
			Field:    "username",
			Reason:   pkgerrs.ReasonAlreadyExists,
			Message:  "username is already taken",
		}}, err)

	case errors.Is(err, pkgerrs.ErrObjectAlreadyExists):
		return outError(http.StatusConflict, httpdto.ErrorCodeConflict, "The resource already exists.", nil, err)
	}

	return internalError(err)
}

func invalidRequest(msg string, details []pkgerrs.FieldError, reason error) *pkgerrs.OutErr {
	return outError(http.StatusBadRequest, httpdto.ErrorCodeInvalidRequest, msg, details, reason)
}

func internalError(reason error) *pkgerrs.OutErr {
	return outError(http.StatusInternalServerError, httpdto.ErrorCodeInternalError, "An unexpected error occurred. Please retry later.", nil, reason)
}

func outError(status int, code httpdto.ErrorCode, msg string, details []pkgerrs.FieldError, reason error) *pkgerrs.OutErr {
	return pkgerrs.NewOutError(status, string(code), msg, details, reason)
}

func invalidInput(err error) *pkgerrs.OutErr {
	cause := err
	var w *ucerrs.WrappedError
	for errors.As(cause, &w) && w.Reason != nil {
		cause = w.Reason
	}

	location := pkgerrs.LocationBody
	var located *pkgerrs.LocatedError
	if errors.As(cause, &located) && located.Location != "" {
		location = located.Location
	}

	detail := pkgerrs.FieldError{
		Location: location,
		Reason:   pkgerrs.ReasonInvalidValue,
	}

	var requiredErr *pkgerrs.ValueRequiredError
	var invalidErr *pkgerrs.ValueInvalidError
	switch {
	case errors.As(cause, &requiredErr):
		detail.Field = requiredErr.ParamName
		detail.Reason = pkgerrs.ReasonRequired
		detail.Message = fmt.Sprintf("%s is required", detail.Field)
	case errors.As(cause, &invalidErr):
		detail.Field = invalidErr.ParamName
		detail.Reason = reasonForField(detail.Field)
		detail.Message = messageForField(detail.Field, invalidErr.Reason)
	default:
		detail.Message = cause.Error()
	}

	if location == pkgerrs.LocationQuery || location == pkgerrs.LocationPath {
		return invalidRequest("One or more parameters are invalid.", []pkgerrs.FieldError{detail}, err)
	}

	return outError(http.StatusUnprocessableEntity, httpdto.ErrorCodeValidationFailed, "The request failed validation.", []pkgerrs.FieldError{detail}, err)
}

func reasonForField(field string) string {
	switch field {
	case "source", "grade", "employment_type", "employment_types", "language":
		return pkgerrs.ReasonInvalidEnum
	default:
		return pkgerrs.ReasonOutOfRange
	}
}

func messageForField(field string, reason error) string {
	if reason != nil {
		return fmt.Sprintf("%s: %v", field, reason)
	}
	switch field {
	case "limit":
		return "limit must be between 1 and 100"
	case "offset":
		return "offset must be greater than or equal to 0"
	case "telegram_id_or_username":
		return "pass exactly one of telegram_id or username"
	default:
		return fmt.Sprintf("%s is invalid", field)
	}
}
