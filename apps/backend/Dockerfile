FROM golang:1.26.2-alpine3.23 AS build

WORKDIR /app
RUN mkdir -p /bin

ADD go.mod .
ADD go.sum .

RUN go mod download

COPY . .

RUN CGO_ENABLED=0 go build \
    -trimpath \
    -ldflags="-s -w" \
    -o /app/bin/backend ./cmd/app

FROM alpine:3.23 AS runtime

RUN apk update --no-cache && apk add --no-cache ca-certificates

WORKDIR /app

COPY --from=build /app/bin/backend /app/backend

ENTRYPOINT [ "/app/backend" ]