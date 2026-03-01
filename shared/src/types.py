from enum import Enum


class SourceType(str, Enum):
    USER_SUBMITTED = "user_submitted"
    SLACK_IMPORT = "slack_import"
    BATCH_IMPORT = "batch_import"
