"""Domain errors. Each maps to an HTTP status and a stable `error_code` that
the frontend can rely on; the handler lives in app/main.py."""


class AppError(Exception):
    status_code = 500
    error_code = "INTERNAL_ERROR"

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class UserAlreadyExistsError(AppError):
    status_code = 409
    error_code = "USER_ALREADY_EXISTS"

    def __init__(self, email: str):
        super().__init__(f"An account with email '{email}' already exists.")


class InvalidCredentialsError(AppError):
    status_code = 401
    error_code = "INVALID_CREDENTIALS"

    def __init__(self, message: str = "Incorrect email or password."):
        super().__init__(message)


class InvalidTokenError(AppError):
    status_code = 401
    error_code = "INVALID_TOKEN"

    def __init__(self, message: str = "Could not validate credentials."):
        super().__init__(message)


class DocumentNotFoundError(AppError):
    status_code = 404
    error_code = "DOCUMENT_NOT_FOUND"

    def __init__(self, document_id=None):
        super().__init__(f"Document {document_id} not found." if document_id else "Document not found.")


class UnsupportedFileFormatError(AppError):
    status_code = 415
    error_code = "UNSUPPORTED_FILE_FORMAT"


class FileSizeLimitExceededError(AppError):
    status_code = 413
    error_code = "FILE_TOO_LARGE"

    def __init__(self, max_bytes: int):
        super().__init__(f"File exceeds the {max_bytes // (1024 * 1024)} MB upload limit.")


class DocumentProcessingError(AppError):
    status_code = 422
    error_code = "DOCUMENT_PROCESSING_FAILED"


class DocumentNotReadyError(AppError):
    status_code = 409
    error_code = "DOCUMENT_NOT_READY"


class VectorStoreError(AppError):
    error_code = "VECTOR_STORE_ERROR"


class LLMError(AppError):
    status_code = 503
    error_code = "LLM_UNAVAILABLE"
