"""Import every model so Base.metadata knows all 18 tables (used by Alembic and tests)."""
from app.models.audit import AuditLog
from app.models.base import Base
from app.models.collaboration import CollaborationRequest, TermPaperCollaborator
from app.models.course_module import CourseModule
from app.models.discussion import Discussion, DiscussionComment
from app.models.feedback import Feedback, FeedbackUpvote
from app.models.issue import GradedItemIssue
from app.models.proposal import Proposal
from app.models.research_paper import ResearchPaper
from app.models.review import FeedbackReview, ProposalReview, SubmissionReview, TermPaperReview
from app.models.submission import PaperSubmission
from app.models.term_paper import TermPaper
from app.models.user import User

__all__ = [
    "Base", "User", "CourseModule", "ResearchPaper", "Discussion", "DiscussionComment", "PaperSubmission",
    "SubmissionReview", "ProposalReview", "TermPaperReview", "FeedbackReview", "Proposal", "TermPaper",
    "TermPaperCollaborator", "CollaborationRequest", "Feedback", "FeedbackUpvote", "GradedItemIssue", "AuditLog",
]
