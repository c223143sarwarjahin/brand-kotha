"""Idempotent demo-data seeder (A1, `make seed`).

Safe to run any number of times: every row is looked up by its natural
key first (email, handle, title+brand, the pair unique constraints) and
only inserted if missing, so three consecutive runs leave the database
in exactly the same state as one run.

Builds a believable Dhaka/Chattogram cohort across Beauty, Skincare,
Fashion and Food (PRD §11's cold-start mitigation niches), with the
singleton `platform_settings` row pinned to `charge_enabled=False` — a
free trial, which is the only state this seed data should ever describe.
"""

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.application import Application, ApplicationStatus, DeliverableStatus
from app.models.brand_profile import BrandProfile
from app.models.campaign import Campaign, CampaignStatus, CampaignType
from app.models.conversation import Conversation, Message
from app.models.payment import Payment, PaymentKind, PaymentStatus
from app.models.profile import MembershipTier, PlatformEnum, Profile
from app.models.review import Review
from app.models.settings import PlatformSettings
from app.models.user import User, UserRole, UserStatus
from app.modules.matching.engine import calculate_match_score

# Demo-only credential, identical on every seeded account — not a real secret.
SEED_PASSWORD = "Trial1234!"  # nosec B105

BRANDS = [
    # (city, niche, brand_name, budget_min, budget_max)
    ("Dhaka", "Beauty", "Glow Dhaka Cosmetics", 5_000, 25_000),
    ("Dhaka", "Skincare", "Dermacare BD", 4_000, 20_000),
    ("Dhaka", "Fashion", "Threads of Dhaka", 8_000, 30_000),
    ("Dhaka", "Food", "Biriyani House Dhaka", 3_000, 15_000),
    ("Chattogram", "Beauty", "Port City Beauty Co.", 6_000, 28_000),
    ("Chattogram", "Skincare", "Chatto Skin Clinic", 4_000, 18_000),
    ("Chattogram", "Fashion", "Bay Fashion House", 7_000, 26_000),
    ("Chattogram", "Food", "Chattogram Street Eats", 3_000, 12_000),
]

CREATORS = [
    # (display_name, handle, niche, platform, followers, rate_bdt)
    ("Nadia Islam", "nadia.glow", "Beauty", PlatformEnum.INSTAGRAM, 42_000, 8_000),
    ("Rafiq Hasan", "rafiq.reviews", "Tech", PlatformEnum.YOUTUBE, 68_000, 15_000),
    ("Tasnim Ahmed", "tasnim.style", "Fashion", PlatformEnum.INSTAGRAM, 95_000, 20_000),
    ("Samira Khan", "samira.skin", "Skincare", PlatformEnum.TIKTOK, 31_000, 6_000),
    ("Imran Chowdhury", "imran.eats", "Food", PlatformEnum.FACEBOOK, 54_000, 9_000),
    ("Farzana Akter", "farzana.beauty", "Beauty", PlatformEnum.TIKTOK, 112_000, 25_000),
    ("Kamal Uddin", "kamal.foodie", "Food", PlatformEnum.INSTAGRAM, 27_000, 5_000),
    ("Mitu Rahman", "mitu.fits", "Fashion", PlatformEnum.INSTAGRAM, 61_000, 12_000),
    ("Sabbir Ahmed", "sabbir.skincare", "Skincare", PlatformEnum.YOUTUBE, 18_000, 4_000),
    ("Priya Das", "priya.lifestyle", "Beauty", PlatformEnum.INSTAGRAM, 145_000, 30_000),
    ("Jahid Hossain", "jahid.tech", "Tech", PlatformEnum.FACEBOOK, 39_000, 7_000),
    ("Lamia Sultana", "lamia.fashionista", "Fashion", PlatformEnum.TIKTOK, 83_000, 18_000),
]


async def _get_or_create_brand(
    db: AsyncSession, *, city: str, niche: str, name: str, budget_min: int, budget_max: int
) -> User:
    email = f"brand.{niche.lower()}.{city.lower()}@seed.brandkotha.com"
    user = await db.scalar(select(User).where(User.email == email))
    if user:
        return user

    user = User(
        email=email,
        password_hash=get_password_hash(SEED_PASSWORD),
        role=UserRole.BRAND,
        status=UserStatus.ACTIVE,
        email_verified_at=datetime.now(UTC),
    )
    db.add(user)
    await db.flush()

    db.add(
        BrandProfile(
            id=user.id,
            brand_name=name,
            industry=niche,
            website_url=f"https://{name.lower().replace(' ', '')}.example.com",
            budget_min_bdt=budget_min,
            budget_max_bdt=budget_max,
            bio=f"{name} — a {niche.lower()} brand based in {city}, Bangladesh.",
            past_campaigns=[],
            is_verified=True,
            membership_tier=MembershipTier.FREE,
        )
    )
    await db.flush()
    return user


async def _get_or_create_creator(
    db: AsyncSession,
    *,
    display_name: str,
    handle: str,
    niche: str,
    platform: PlatformEnum,
    followers: int,
    rate_bdt: int,
) -> User:
    email = f"creator.{handle}@seed.brandkotha.com"
    user = await db.scalar(select(User).where(User.email == email))
    if user:
        return user

    user = User(
        email=email,
        password_hash=get_password_hash(SEED_PASSWORD),
        role=UserRole.CREATOR,
        status=UserStatus.ACTIVE,
        email_verified_at=datetime.now(UTC),
    )
    db.add(user)
    await db.flush()

    db.add(
        Profile(
            id=user.id,
            display_name=display_name,
            handle=f"@{handle}",
            niche=niche,
            platform=platform,
            followers_count=followers,
            rate_or_budget_bdt=rate_bdt,
            bio=f"{display_name} creates {niche.lower()} content on {platform.value.title()}.",
            is_verified=followers > 50_000,
            membership_tier=MembershipTier.FREE,
            avg_rating=Decimal("0.00"),
            review_count=0,
        )
    )
    await db.flush()
    return user


async def _get_or_create_campaign(
    db: AsyncSession,
    *,
    brand: User,
    title: str,
    category: str,
    platform: PlatformEnum,
    budget_bdt: int,
) -> Campaign:
    campaign = await db.scalar(
        select(Campaign).where(Campaign.brand_id == brand.id, Campaign.title == title)
    )
    if campaign:
        return campaign

    campaign = Campaign(
        brand_id=brand.id,
        title=title,
        category=category,
        platform=platform,
        budget_bdt=budget_bdt,
        deliverables=["1 Reel", "2 Stories"],
        campaign_type=CampaignType.PAID_PROMO,
        status=CampaignStatus.OPEN,
        deadline=(datetime.now(UTC) + timedelta(days=30)).date(),
        objective=f"Drive awareness for {title} among local {category.lower()} audiences.",
        screening_question="Why is this campaign a good fit for your audience?",
    )
    db.add(campaign)
    await db.flush()
    return campaign


async def _get_or_create_application(
    db: AsyncSession,
    *,
    campaign: Campaign,
    creator: User,
    creator_profile: Profile,
    status: ApplicationStatus,
) -> Application:
    application = await db.scalar(
        select(Application).where(
            Application.campaign_id == campaign.id, Application.creator_id == creator.id
        )
    )
    if application:
        return application

    score, breakdown = calculate_match_score(
        creator_niche=creator_profile.niche,
        creator_platform=creator_profile.platform.value,
        creator_rate_bdt=creator_profile.rate_or_budget_bdt,
        campaign_category=campaign.category,
        campaign_platform=campaign.platform.value,
        campaign_budget_bdt=campaign.budget_bdt,
    )
    application = Application(
        campaign_id=campaign.id,
        creator_id=creator.id,
        proposed_rate_bdt=creator_profile.rate_or_budget_bdt,
        pitch_message=(
            f"I'd love to collaborate on {campaign.title} — my audience matches your niche."
        ),
        match_score=score,
        match_breakdown=breakdown,
        status=status,
        screening_answer="My audience actively engages with this exact category every week.",
        deliverable_status=DeliverableStatus.APPROVED
        if status == ApplicationStatus.ACCEPTED
        else DeliverableStatus.IN_PROGRESS,
    )
    db.add(application)
    await db.flush()
    return application


async def _get_or_create_conversation_with_message(
    db: AsyncSession, *, user_a: User, user_b: User, body: str
) -> Conversation:
    user_one, user_two = sorted([user_a, user_b], key=lambda u: str(u.id))
    conversation = await db.scalar(
        select(Conversation).where(
            Conversation.user_one_id == user_one.id, Conversation.user_two_id == user_two.id
        )
    )
    if conversation:
        return conversation

    conversation = Conversation(
        user_one_id=user_one.id,
        user_two_id=user_two.id,
        last_message_at=datetime.now(UTC),
    )
    db.add(conversation)
    await db.flush()

    db.add(Message(conversation_id=conversation.id, sender_id=user_a.id, body=body))
    await db.flush()
    return conversation


async def _get_or_create_review(
    db: AsyncSession,
    *,
    application: Application,
    from_user: User,
    to_user: User,
    stars: int,
    comment: str,
) -> Review:
    review = await db.scalar(
        select(Review).where(
            Review.application_id == application.id, Review.from_user_id == from_user.id
        )
    )
    if review:
        return review

    review = Review(
        application_id=application.id,
        from_user_id=from_user.id,
        to_user_id=to_user.id,
        stars=stars,
        comment=comment,
    )
    db.add(review)
    await db.flush()
    return review


async def _get_or_create_payment(
    db: AsyncSession,
    *,
    user: User,
    kind: PaymentKind,
    amount_bdt: int,
    idempotency_key: str,
    status: PaymentStatus,
) -> Payment:
    payment = await db.scalar(select(Payment).where(Payment.idempotency_key == idempotency_key))
    if payment:
        return payment

    payment = Payment(
        user_id=user.id,
        kind=kind,
        amount_bdt=amount_bdt,
        gateway_provider="mock_sandbox",
        gateway_trx_id=f"MOCK-{idempotency_key}",
        idempotency_key=idempotency_key,
        status=status,
        confirmed_at=datetime.now(UTC) if status == PaymentStatus.CONFIRMED else None,
    )
    db.add(payment)
    await db.flush()
    return payment


async def seed(db: AsyncSession) -> None:
    settings_row = await db.get(PlatformSettings, 1)
    if settings_row is None:
        db.add(PlatformSettings(id=1, charge_enabled=False))
        await db.flush()

    brand_users: list[User] = []
    for city, niche, name, budget_min, budget_max in BRANDS:
        brand_users.append(
            await _get_or_create_brand(
                db, city=city, niche=niche, name=name, budget_min=budget_min, budget_max=budget_max
            )
        )

    creator_users: list[tuple[User, Profile]] = []
    for display_name, handle, niche, platform, followers, rate_bdt in CREATORS:
        user = await _get_or_create_creator(
            db,
            display_name=display_name,
            handle=handle,
            niche=niche,
            platform=platform,
            followers=followers,
            rate_bdt=rate_bdt,
        )
        profile = await db.get(Profile, user.id)
        if profile is None:
            raise RuntimeError(f"Creator profile missing for just-created user {user.id}")
        creator_users.append((user, profile))

    campaigns: list[Campaign] = []
    for brand_user, (_city, niche, name, _, budget_max) in zip(brand_users, BRANDS, strict=True):
        # Every brand niche (Beauty/Skincare/Fashion/Food) has at least one
        # matching creator in CREATORS by construction — pick its platform
        # so the campaign and its best-fit creators actually align.
        platform = next(p for _, _, n, p, _, _ in CREATORS if n == niche)
        campaigns.append(
            await _get_or_create_campaign(
                db,
                brand=brand_user,
                title=f"{name} — {niche} Collaboration",
                category=niche,
                platform=platform,
                budget_bdt=budget_max,
            )
        )

    # Every campaign gets pitches from every creator sharing its niche —
    # realistic match-score variety, same-niche campaigns compete for the
    # same pool of creators.
    accepted_pairs: list[tuple[Campaign, User]] = []
    for campaign in campaigns:
        matching_creators = [
            (user, profile) for user, profile in creator_users if profile.niche == campaign.category
        ]
        for i, (creator_user, creator_profile) in enumerate(matching_creators):
            status = ApplicationStatus.ACCEPTED if i == 0 else ApplicationStatus.PENDING
            await _get_or_create_application(
                db,
                campaign=campaign,
                creator=creator_user,
                creator_profile=creator_profile,
                status=status,
            )
            if status == ApplicationStatus.ACCEPTED:
                accepted_pairs.append((campaign, creator_user))

    for campaign, creator_user in accepted_pairs:
        brand_user = next(u for u in brand_users if u.id == campaign.brand_id)
        await _get_or_create_conversation_with_message(
            db,
            user_a=brand_user,
            user_b=creator_user,
            body=f"Excited to work with you on {campaign.title}! Let's align on deliverables.",
        )

    # A couple of completed, reviewed collaborations.
    for campaign, creator_user in accepted_pairs[:2]:
        brand_user = next(u for u in brand_users if u.id == campaign.brand_id)
        application = await db.scalar(
            select(Application).where(
                Application.campaign_id == campaign.id, Application.creator_id == creator_user.id
            )
        )
        if application is None:
            raise RuntimeError(
                f"Expected application for campaign={campaign.id} creator={creator_user.id}"
            )
        await _get_or_create_review(
            db,
            application=application,
            from_user=brand_user,
            to_user=creator_user,
            stars=5,
            comment="Delivered exactly what we asked for, on time.",
        )
        await _get_or_create_review(
            db,
            application=application,
            from_user=creator_user,
            to_user=brand_user,
            stars=5,
            comment="Clear brief, fast payment, would collaborate again.",
        )

    # Sample payments — membership + a campaign boost, one pending one confirmed.
    if creator_users:
        await _get_or_create_payment(
            db,
            user=creator_users[0][0],
            kind=PaymentKind.MEMBERSHIP,
            amount_bdt=299,
            idempotency_key="seed-membership-0001",
            status=PaymentStatus.CONFIRMED,
        )
    if brand_users:
        await _get_or_create_payment(
            db,
            user=brand_users[0],
            kind=PaymentKind.BOOST_CAMPAIGN,
            amount_bdt=499,
            idempotency_key="seed-boost-0001",
            status=PaymentStatus.PENDING,
        )

    await db.commit()


async def main() -> None:
    async with AsyncSessionLocal() as db:
        await seed(db)
    print("Seed complete.")


if __name__ == "__main__":
    asyncio.run(main())
