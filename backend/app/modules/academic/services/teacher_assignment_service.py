# File Name: teacher_assignment_service.py
# Description: Service layer for Teacher Assignment business logic — validation of class, subject, teacher role/status, duplicate checks, RBAC Data Scoping, CRUD, and restore operations.
# Created At: 2026-07-23
# Created By: Tam Khang
# Updated At: 2026-07-26
# Updated By: Tam Khang

import logging
from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.modules.notification import service as notification_service

from models.models import User, Role
from app.modules.academic.models import TeacherSubject
from app.modules.academic.repository import (
    ClassRepository,
    SubjectRepository,
    TeacherAssignmentRepository,
)
from app.modules.academic.scoping import check_class_access

logger = logging.getLogger("teacher_assignment_service")


class TeacherAssignmentService:
    @staticmethod
    def assign_teacher(
        db: Session,
        class_id: UUID,
        teacher_id: UUID,
        subject_id: UUID,
        status_val: str = "ACTIVE"
    ) -> TeacherSubject:
        """
        Assign a teacher to teach a subject in a class.
        Raises 404 ERR-ACAD-CLASS_NOT_FOUND if class does not exist.
        Raises 404 ERR-ACAD-SUBJECT_NOT_FOUND if subject does not exist.
        Raises 400 ERR-ACAD-INVALID_TEACHER_ROLE if user is not role Teacher or status is not Active.
        Raises 409 ERR-ACAD-ASSIGNMENT_EXISTS if assignment already exists.
        """
        # 1. Validate class_id exists
        cls = ClassRepository.get_by_id(db, class_id)
        if not cls:
            logger.warning("Teacher assignment failed — class_id not found: %s", class_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "ERR-ACAD-CLASS_NOT_FOUND",
                    "message": "Class not found."
                }
            )

        # 2. Validate subject_id exists
        subject = SubjectRepository.get_by_id(db, subject_id)
        if not subject:
            logger.warning("Teacher assignment failed — subject_id not found: %s", subject_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "ERR-ACAD-SUBJECT_NOT_FOUND",
                    "message": "Subject not found."
                }
            )

        # 3. Validate teacher_id role Teacher (or HomeroomTeacher/head_teacher) + status Active
        from sqlalchemy import func
        from app.modules.auth.access_policy import TEACHER_ROLES
        valid_teacher = (
            db.query(User)
            .join(Role, User.role_id == Role.role_id)
            .filter(
                User.user_id == teacher_id,
                func.lower(Role.name).in_(TEACHER_ROLES),
                User.status.in_(["Active", "ACTIVE"])
            )
            .first()
        )
        if not valid_teacher:
            logger.warning(
                "Teacher assignment failed — user %s is not active Teacher", teacher_id
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "ERR-ACAD-INVALID_TEACHER_ROLE",
                    "message": "Invalid teacher (must have Teacher role and Active status)."
                }
            )

        # 4. Validate not already actively assigned; reactivate if previously soft-deleted
        existing_any = (
            db.query(TeacherSubject)
            .filter(
                TeacherSubject.class_id == class_id,
                TeacherSubject.teacher_id == teacher_id,
                TeacherSubject.subject_id == subject_id,
            )
            .first()
        )
        if existing_any and existing_any.status != "DELETED":
            logger.warning(
                "Teacher assignment failed — assignment exists for teacher %s, class %s, subject %s",
                teacher_id, class_id, subject_id
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "ERR-ACAD-ASSIGNMENT_EXISTS",
                    "message": "Teacher assignment for this subject in this class already exists."
                }
            )

        # 5. Insert or reactivate assignment record
        kwargs = {}
        if status_val and status_val != "ACTIVE":
            kwargs["status"] = status_val

        if status_val == "ACTIVE":
            # Staged first; the repository commit persists assignment and notification together.
            notification_service.notify(
                db, [teacher_id], "TEACHING_ASSIGNED", "Phân công giảng dạy mới",
                f"Bạn được phân công dạy môn {subject.subject_name} tại lớp {cls.class_name}.",
                "/teacher/classes",
            )
        if existing_any:
            existing_any.status = status_val or "ACTIVE"
            db.commit()
            db.refresh(existing_any)
            assignment = existing_any
        else:
            assignment = TeacherAssignmentRepository.create(
                db=db,
                class_id=class_id,
                teacher_id=teacher_id,
                subject_id=subject_id,
                **kwargs
            )
        logger.info(
            "Domain Event: EVT-ACAD-TEACHER_ASSIGNED - class_id: %s, teacher_id: %s, subject_id: %s",
            class_id, teacher_id, subject_id
        )
        return assignment

    @staticmethod
    def list_assignments_in_class(
        db: Session,
        class_id: UUID,
        status_val: Optional[str] = None,
        current_user: Optional[User] = None
    ) -> List[TeacherSubject]:
        """
        List teacher assignments for a specific class with RBAC Data Scoping.
        Raises 404 ERR-ACAD-CLASS_NOT_FOUND if class does not exist.
        """
        cls = ClassRepository.get_by_id(db, class_id)
        if not cls:
            logger.warning("List teacher assignments failed — class_id not found: %s", class_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "ERR-ACAD-CLASS_NOT_FOUND",
                    "message": "Class not found."
                }
            )

        if current_user:
            check_class_access(db, current_user, class_id)

        if status_val:
            return TeacherAssignmentRepository.list_by_class_id(db, class_id, status=status_val)
        return TeacherAssignmentRepository.list_by_class_id(db, class_id)

    @staticmethod
    def unassign_teacher(
        db: Session,
        class_id: UUID,
        teacher_id: UUID,
        subject_id: UUID
    ) -> None:
        """
        Unassign a teacher from teaching a subject in a class.
        Raises 404 ERR-ACAD-CLASS_NOT_FOUND if class does not exist.
        Raises 404 ERR-ACAD-ASSIGNMENT_NOT_FOUND if assignment does not exist.
        """
        cls = ClassRepository.get_by_id(db, class_id)
        if not cls:
            logger.warning("Unassign teacher failed — class_id not found: %s", class_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "ERR-ACAD-CLASS_NOT_FOUND",
                    "message": "Class not found."
                }
            )

        assignment = TeacherAssignmentRepository.get_assignment(
            db, class_id=class_id, teacher_id=teacher_id, subject_id=subject_id
        )
        if not assignment:
            logger.warning(
                "Unassign teacher failed — assignment not found for teacher %s, class %s, subject %s",
                teacher_id, class_id, subject_id
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "ERR-ACAD-ASSIGNMENT_NOT_FOUND",
                    "message": "Teacher assignment record not found."
                }
            )

        TeacherAssignmentRepository.delete(db, assignment)
        logger.info(
            "Domain Event: EVT-ACAD-TEACHER_UNASSIGNED - class_id: %s, teacher_id: %s, subject_id: %s",
            class_id, teacher_id, subject_id
        )

    @staticmethod
    def restore_assignment(
        db: Session,
        class_id: UUID,
        teacher_id: UUID,
        subject_id: UUID
    ) -> TeacherSubject:
        """
        Restore a soft-deleted teacher assignment record for Admin.
        Raises 404 if assignment record does not exist.
        """
        results = TeacherAssignmentRepository.filter_teacher_assignments(
            db, class_id=class_id, teacher_id=teacher_id, subject_id=subject_id, exclude_status=None
        )
        if not results:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "ERR-ACAD-ASSIGNMENT_NOT_FOUND",
                    "message": "Teacher assignment record not found."
                }
            )
        assignment = results[0]
        TeacherAssignmentRepository.restore(db, assignment)
        logger.info("Domain Event: EVT-ACAD-TEACHER_ASSIGNMENT_RESTORED - class_id: %s, teacher_id: %s, subject_id: %s", class_id, teacher_id, subject_id)
        return assignment
