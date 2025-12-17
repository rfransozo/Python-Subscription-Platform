from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.domain.organization.entities import Member, Organization, OrganizationId
from src.domain.organization.repository import OrganizationRepository
from src.domain.user.entities import UserId
from src.infrastructure.persistence.models import MemberModel, OrganizationModel


class SQLAlchemyOrganizationRepository(OrganizationRepository):
    """SQLAlchemy implementation of OrganizationRepository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _member_to_entity(self, model: MemberModel) -> Member:
        """Convert member model to domain value object."""
        return Member(
            user_id=UserId(value=model.user_id),
            role=model.role,
            status=model.status,
            joined_at=model.joined_at,
        )

    def _to_entity(self, model: OrganizationModel) -> Organization:
        """Convert SQLAlchemy model to domain entity."""
        members = [self._member_to_entity(m) for m in model.members]
        return Organization(
            id=OrganizationId(value=model.id),
            name=model.name,
            owner_id=UserId(value=model.owner_id),
            members=members,
            is_active=model.is_active,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    def _to_model(self, entity: Organization) -> OrganizationModel:
        """Convert domain entity to SQLAlchemy model."""
        return OrganizationModel(
            id=entity.id.value,
            name=entity.name,
            owner_id=entity.owner_id.value,
            is_active=entity.is_active,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )

    async def get_by_id(self, org_id: OrganizationId) -> Organization | None:
        """Get organization by ID."""
        result = await self._session.execute(
            select(OrganizationModel)
            .options(selectinload(OrganizationModel.members))
            .where(OrganizationModel.id == org_id.value)
        )
        model = result.scalar_one_or_none()
        return self._to_entity(model) if model else None

    async def save(self, organization: Organization) -> Organization:
        """Save organization (create or update)."""
        existing = await self._session.get(
            OrganizationModel,
            organization.id.value,
            options=[selectinload(OrganizationModel.members)],
        )

        if existing:
            # Update existing organization
            existing.name = organization.name
            existing.owner_id = organization.owner_id.value
            existing.is_active = organization.is_active
            existing.updated_at = organization.updated_at

            # Sync members
            existing_member_ids = {m.user_id for m in existing.members}
            new_member_ids = {m.user_id.value for m in organization.members}

            # Remove members no longer in the list
            for member in list(existing.members):
                if member.user_id not in new_member_ids:
                    existing.members.remove(member)

            # Update or add members
            for member in organization.members:
                existing_member = next(
                    (m for m in existing.members if m.user_id == member.user_id.value),
                    None,
                )
                if existing_member:
                    existing_member.role = member.role
                    existing_member.status = member.status
                else:
                    existing.members.append(
                        MemberModel(
                            organization_id=organization.id.value,
                            user_id=member.user_id.value,
                            role=member.role,
                            status=member.status,
                            joined_at=member.joined_at,
                        )
                    )

            await self._session.flush()
            return self._to_entity(existing)
        else:
            # Create new organization
            model = self._to_model(organization)
            model.members = [
                MemberModel(
                    organization_id=organization.id.value,
                    user_id=m.user_id.value,
                    role=m.role,
                    status=m.status,
                    joined_at=m.joined_at,
                )
                for m in organization.members
            ]
            self._session.add(model)
            await self._session.flush()
            return self._to_entity(model)

    async def delete(self, org_id: OrganizationId) -> None:
        """Delete organization by ID."""
        result = await self._session.execute(
            select(OrganizationModel).where(OrganizationModel.id == org_id.value)
        )
        model = result.scalar_one_or_none()
        if model:
            await self._session.delete(model)
            await self._session.flush()

    async def list_by_user(self, user_id: UserId) -> list[Organization]:
        """List all organizations where user is a member."""
        result = await self._session.execute(
            select(OrganizationModel)
            .options(selectinload(OrganizationModel.members))
            .join(MemberModel)
            .where(MemberModel.user_id == user_id.value)
        )
        models = result.scalars().unique().all()
        return [self._to_entity(m) for m in models]

    async def exists_by_name(self, name: str) -> bool:
        """Check if organization with name exists."""
        result = await self._session.execute(
            select(OrganizationModel.id).where(OrganizationModel.name == name)
        )
        return result.scalar_one_or_none() is not None

