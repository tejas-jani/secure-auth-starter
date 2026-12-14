from pydantic import BaseModel

from app.api.schemas.common import Email, NewPassword, PersonName, RegistrationEmail, RequiredText


class RegisterRequest(BaseModel):
    name: PersonName
    email: RegistrationEmail
    password: NewPassword


class LoginRequest(BaseModel):
    email: Email
    password: RequiredText


class VerifyEmailRequest(BaseModel):
    token: RequiredText


class ForgotPasswordRequest(BaseModel):
    email: Email


class ResetPasswordRequest(BaseModel):
    token: RequiredText
    new_password: NewPassword
