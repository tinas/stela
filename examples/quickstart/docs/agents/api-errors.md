# API errors

Return errors as `application/problem+json` with `type`, `title` and `status`. Never return a bare string: the web client parses every error body.
