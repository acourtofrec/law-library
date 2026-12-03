"""Import every model so Alembic sees the whole schema."""
from app.models.accounts import (  # noqa: F401
    AuthSession, ChurchMember, MfaCredential, Notification, NotificationPreference,
    RequestLog, SmsSubscription, User, VerificationCode,
)
from app.models.agreements import AgreementAcceptance, AgreementVersion  # noqa: F401
from app.models.billing import (  # noqa: F401
    DailyCaseCounter, Payment, PaywallEvent, Subscription, Tier, TierPrice,
)
from app.models.community import (  # noqa: F401
    BoardBlock, BoardCategory, BoardLike, BoardMention, BoardPost, BoardReport, BoardRule, BoardThread,
    ModerationAction,
)
from app.models.library import (  # noqa: F401
    ChecklistTemplate, Citation, Court, DeadlineRule, DocumentChunk, ResourceLink,
    EducationItem, Jurisdiction, LibraryDocument, SavedDocument,
)
from app.models.matters import (  # noqa: F401
    AgentJob, AttorneyReferral, ChecklistItem, Deadline, FolderKey, FolderShare, Intake, KeyUnlockEvent,
    Matter, MatterOption, ShareAccessLog, UploadSession, UserDocument,
)
from app.models.devices import DeviceToken  # noqa: F401
from app.models.research import (  # noqa: F401
    Docket, DocketEntry, DocumentNote, DocumentTopic, Guide, Judge, MirrorFile, ResearchAlert, Topic,
)
from app.models.messaging import Message, MessageThread  # noqa: F401
from app.models.publishing import AuditEvent, PublishedRecord, WebhookDelivery  # noqa: F401
from app.models.special_master import (  # noqa: F401
    AvailabilitySlot, EcclesiasticalRecord, SessionCredit, SpecialMaster, SpecialMasterSession,
)

from app.db.base import Base  # noqa: E402,F401
from app.models.services import NotaryRequest, NotaryRule, PrintOrder  # noqa: F401,E402
