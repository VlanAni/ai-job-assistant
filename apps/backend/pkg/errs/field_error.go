package errs

const (
	LocationBody   = "body"
	LocationQuery  = "query"
	LocationPath   = "path"
	LocationHeader = "header"
)

const (
	ReasonRequired      = "required"
	ReasonOutOfRange    = "out_of_range"
	ReasonInvalidEnum   = "invalid_enum"
	ReasonInvalidValue  = "invalid_value"
	ReasonAlreadyExists = "already_exists"
	ReasonMalformed     = "malformed"
	ReasonNotFound      = "not_found"
)

type FieldError struct {
	Location string
	Field    string
	Reason   string
	Message  string
}

type LocatedError struct {
	Location string
	Err      error
}

func (e *LocatedError) Error() string { return e.Err.Error() }

func (e *LocatedError) Unwrap() error { return e.Err }

func WithLocation(err error, location string) error {
	if err == nil {
		return nil
	}
	return &LocatedError{Location: location, Err: err}
}
