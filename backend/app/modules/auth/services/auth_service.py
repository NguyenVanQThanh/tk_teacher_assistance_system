# File Name: auth_service.py
# Description: Service layer implementing login, password verification, and JWT token issuance with effective permissions.
# Created At: 2026-07-16
# Created By: Tam Khang
# Updated At: 2026-10-28
# Updated By: Tam Khang

import logging
from datetime import timedelta
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from models.models import User, Role
from app.modules.auth.repository import UserRepository, RoleRepository
from app.modules.auth.schemas import LoginResponse, UserOut
from app.core.security import create_access_token, verify_password, ACCESS_TOKEN_EXPIRE_MINUTES
from .password_service import PasswordService
from .permission_service import PermissionService
logger = logging.getLogger("auth_service")

class AuthService:
    @staticmethod
    def mask_email(email: Optional[str]) -> Optional[str]:
        """
        Mask email address for privacy (e.g., thanhnguyen@gmail.com -> t***@gmail.com).
        """
        if not email:
            return None
        try:
            parts = email.split("@")
            if len(parts) != 2:
                return email
            name, domain = parts
            if len(name) <= 1:
                masked_name = name + "***"
            else:
                masked_name = name[0] + "***"
            return f"{masked_name}@{domain}"
        except Exception:
            return email

    @staticmethod
    def mask_phone(phone: Optional[str]) -> Optional[str]:
        """
        Mask phone number for privacy (e.g., 0912345678 -> 0******678).
        Keeps the first digit and the last 3 digits, masking the rest.
        """
        if not phone:
            return None
        try:
            if len(phone) <= 4:
                return phone[:1] + "*" * (len(phone) - 1)
            prefix = phone[0]
            suffix = phone[-3:]
            masked_middle = "*" * (len(phone) - 4)
            return f"{prefix}{masked_middle}{suffix}"
        except Exception:
            return phone

    @staticmethod
    def authenticate_user(db: Session, identifier: str, password_plain: str) -> User:
        """
        Authenticate a user by phone number only (email login is not allowed).
        Verifies the hashed password and checks the user status.
        """
        # 1. Search for user by phone number only
        user = UserRepository.get_by_phone(db, identifier)

        # 2. If user not found, raise invalid credentials error
        if not user:
            logger.warning("Domain Event: EVT-AUTH-LOGIN_FAILED - User not found for identifier: %s", identifier)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "code": "ERR-AUTH-INVALID_CREDENTIALS",
                    "message": "Incorrect username or password."
                }
            )

        # 4. Verify password (support direct match and capitalized fallback for demo convenience)
        is_valid_pw = verify_password(password_plain, user.password_hash)
        if not is_valid_pw and password_plain:
            is_valid_pw = verify_password(password_plain.capitalize(), user.password_hash)

        if not is_valid_pw:
            logger.warning("Domain Event: EVT-AUTH-LOGIN_FAILED - Incorrect password for user_id: %s", user.user_id)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "code": "ERR-AUTH-INVALID_CREDENTIALS",
                    "message": "Incorrect username or password."
                }
            )

        # 5. Check user status (case-insensitive allow-list: only ACTIVE may authenticate)
        st = (user.status or "").strip().upper()
        if st == "DELETED":
            logger.warning("Domain Event: EVT-AUTH-LOGIN_FAILED - Deleted user attempted login: %s", user.user_id)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "code": "ERR-AUTH-INVALID_CREDENTIALS",
                    "message": "Incorrect username or password."
                }
            )
        if st in ("BLOCKED", "SUSPENDED"):
            logger.warning("Domain Event: EVT-AUTH-LOGIN_FAILED - Blocked/suspended user attempted login: %s", user.user_id)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "ERR-AUTH-ACCOUNT_BLOCKED",
                    "message": "Your account has been blocked."
                }
            )
        if st != "ACTIVE":
            logger.warning("Domain Event: EVT-AUTH-LOGIN_FAILED - Inactive user attempted login: %s", user.user_id)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "ERR-AUTH-ACCOUNT_INACTIVE",
                    "message": "Account has not been activated."
                }
            )

        return user

    @staticmethod
    def issue_access_token(db: Session, user: User) -> LoginResponse:
        """
        Issue a JWT access token and return the login response envelope.
        """
        # 1. Retrieve the role name from database
        role = db.query(Role).filter(Role.role_id == user.role_id).first()
        role_name = role.name if role else "User"

        # 2. Create access token
        expires_delta = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            subject=user.user_id,
            role=role_name,
            expires_delta=expires_delta
        )

        # 3. Mask user email and phone for privacy in response
        email_masked = AuthService.mask_email(user.email)
        phone_masked = AuthService.mask_phone(user.phone)

        # 4. Construct user response info with effective permissions
        perms = list(PermissionService.get_effective_permissions(db, user.user_id, user.role_id))
        user_out = UserOut(
            user_id=user.user_id,
            full_name=user.full_name,
            role=role_name,
            email_masked=email_masked,
            phone_masked=phone_masked,
            permissions=perms,
            is_guest=bool(user.is_guest),
        )

        # 5. Log success event
        logger.info("Domain Event: EVT-AUTH-USER_LOGGED_IN - Successfully authenticated user_id: %s", user.user_id)

        # 6. Return standard envelope response
        return LoginResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=user_out
        )
    @staticmethod
    def create_user(db: Session, full_name: str, phone: str, password_plain: str) -> User:
        """
        Create a new user with hashed password.
        """
        user = UserRepository.get_by_phone(db, phone)
        if user:
            logger.warning("Domain Event: EVT-AUTH-USER_EXISTS - User already exists for phone: %s", phone)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "ERR-AUTH-DUPLICATE_FIELD",
                    "message": "Phone number already exists."
                }
            )
        password_hash = PasswordService.hash_password(password_plain)
        role = RoleRepository.get_by_name(db, "Student")
        user = UserRepository.create(db, full_name, role.role_id, phone, password_hash)
        logger.info("Domain Event: EVT-AUTH-USER_CREATED - Successfully created user_id: %s", user.user_id)
        return user
